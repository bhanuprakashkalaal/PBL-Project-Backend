from datetime import datetime, time, timedelta
from decimal import Decimal
from django.db.models import Avg, Q
from django.utils.dateparse import parse_date
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.permissions import IsAdminRole
from bookings.models import Booking
from .models import Hall, HallAvailability
from .serializers import HallSerializer, HallAvailabilitySerializer

class HallViewSet(viewsets.ModelViewSet):
    serializer_class = HallSerializer

    def get_permissions(self):
        if self.action in ["list", "retrieve", "availability"]:
            return [AllowAny()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = Hall.objects.prefetch_related("reviews")
        if not (self.request.user and self.request.user.is_authenticated and self.request.user.is_admin_user):
            qs = qs.filter(is_active=True)
        else:
            active_param = self.request.query_params.get("is_active")
            if active_param in ("true", "1"):
                qs = qs.filter(is_active=True)
            elif active_param in ("false", "0"):
                qs = qs.filter(is_active=False)

        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(location__icontains=search)
                | Q(address__icontains=search)
                | Q(city__icontains=search)
            )

        location = (self.request.query_params.get("location") or "").strip()
        if location and location.lower() != "all":
            qs = qs.filter(Q(location__icontains=location) | Q(city__icontains=location))

        min_cap = self.request.query_params.get("min_capacity") or self.request.query_params.get("capacity")
        if min_cap and str(min_cap).isdigit():
            qs = qs.filter(capacity__gte=int(min_cap))

        max_price = self.request.query_params.get("max_price")
        if max_price:
            try:
                qs = qs.filter(hourly_price__lte=Decimal(str(max_price)))
            except Exception:
                pass

        min_price = self.request.query_params.get("min_price")
        if min_price:
            try:
                qs = qs.filter(hourly_price__gte=Decimal(str(min_price)))
            except Exception:
                pass

        facility = (self.request.query_params.get("facility") or "").strip()
        if facility:
            for fac in [f.strip() for f in facility.split(",") if f.strip()]:
                qs = qs.filter(facilities__icontains=fac)

        sort = (self.request.query_params.get("sort") or "").strip()
        if sort == "price_asc":
            qs = qs.order_by("hourly_price", "name")
        elif sort == "price_desc":
            qs = qs.order_by("-hourly_price", "name")
        elif sort == "rating_desc":
            qs = qs.annotate(avg_rating=Avg("reviews__rating", filter=Q(reviews__moderation_status="approved"))).order_by(
                "-avg_rating", "-eco_score", "name"
            )
        elif sort == "capacity_desc":
            qs = qs.order_by("-capacity", "name")

        return qs

    @action(detail=True, methods=["get"], url_path="availability")
    def availability(self, request, pk=None):
        hall = self.get_object()
        date_str = request.query_params.get("date")
        if not date_str:
            return Response({"error": "Query parameter 'date' (YYYY-MM-DD) is required."}, status=status.HTTP_400_BAD_REQUEST)
        target_date = parse_date(date_str)
        if not target_date:
            return Response({"error": "Invalid date format. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)

        bookings = Booking.objects.filter(
            hall=hall,
            event_date=target_date,
            status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED],
        )
        blocks = HallAvailability.objects.filter(
            hall=hall,
            date=target_date,
            status__in=[HallAvailability.Status.BLOCKED, HallAvailability.Status.MAINTENANCE],
        )

        # Build hourly windows across hall opening & closing hours
        slots = []
        cursor_dt = datetime.combine(target_date, hall.opening_time)
        close_dt = datetime.combine(target_date, hall.closing_time)
        while cursor_dt + timedelta(hours=1) <= close_dt:
            s_t = cursor_dt.time()
            e_t = (cursor_dt + timedelta(hours=1)).time()
            reason = None
            slot_status = "available"

            for blk in blocks:
                if blk.start_time < e_t and blk.end_time > s_t:
                    slot_status = "blocked"
                    reason = blk.block_reason or f"Unavailable ({blk.status})"
                    break

            if slot_status == "available":
                for bk in bookings:
                    if bk.start_time < e_t and bk.end_time > s_t:
                        slot_status = "booked"
                        reason = f"Booked ({bk.reference})"
                        break

            slots.append({
                "start_time": s_t.strftime("%H:%M"),
                "end_time": e_t.strftime("%H:%M"),
                "status": slot_status,
                "reason": reason,
            })
            cursor_dt += timedelta(hours=1)

        return Response({
            "hall_id": hall.id,
            "hall_name": hall.name,
            "date": target_date.isoformat(),
            "opening_time": hall.opening_time.strftime("%H:%M"),
            "closing_time": hall.closing_time.strftime("%H:%M"),
            "min_booking_hours": hall.min_booking_hours,
            "slots": slots,
            "bookings": [
                {"start_time": b.start_time.strftime("%H:%M"), "end_time": b.end_time.strftime("%H:%M"), "status": b.status}
                for b in bookings
            ],
            "blocks": HallAvailabilitySerializer(blocks, many=True).data,
        })

class HallAvailabilityManageView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        hall = Hall.objects.filter(pk=pk).first()
        if not hall:
            return Response({"error": "Hall not found."}, status=status.HTTP_404_NOT_FOUND)
        payload = dict(request.data)
        payload["hall"] = hall.id
        serializer = HallAvailabilitySerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        slot = serializer.save()
        return Response(HallAvailabilitySerializer(slot).data, status=status.HTTP_201_CREATED)

class SmartFinderRecommendationsView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}
        guest_count = int(data.get("guest_count") or 0)
        duration = float(data.get("duration") or data.get("required_duration") or 3)
        budget = data.get("budget")
        budget_dec = Decimal(str(budget)) if budget not in (None, "", 0, "0") else None
        area = (data.get("preferred_area") or data.get("location") or "").strip().lower()
        required_facilities = [f.strip().lower() for f in (data.get("required_facilities") or []) if str(f).strip()]
        sustainability_pref = bool(data.get("sustainability_preference") or data.get("sustainability"))
        date_str = data.get("event_date") or data.get("date")
        target_date = parse_date(date_str) if date_str else None
        start_str = data.get("start_time")
        start_time_obj = None
        if start_str:
            try:
                start_time_obj = datetime.strptime(start_str[:5], "%H:%M").time()
            except ValueError:
                start_time_obj = None

        halls = Hall.objects.filter(is_active=True).prefetch_related("reviews")
        scored = []

        for hall in halls:
            score = 0.0
            reasons = []
            warnings = []
            is_available = True

            # 1. Capacity (25 pts)
            if guest_count <= 0:
                score += 20
            elif hall.capacity >= guest_count:
                score += 25
                reasons.append(f"Fits {guest_count} guests (capacity {hall.capacity}).")
            else:
                ratio = hall.capacity / max(guest_count, 1)
                score += max(0.0, 25.0 * ratio)
                warnings.append(f"Capacity ({hall.capacity}) is below requested {guest_count} guests.")

            # 2. Budget & Duration (25 pts)
            est_rental = Decimal(hall.hourly_price) * Decimal(str(max(duration, hall.min_booking_hours)))
            if duration < hall.min_booking_hours:
                warnings.append(f"Minimum booking duration is {hall.min_booking_hours}h (requested {duration}h).")
            if budget_dec is None:
                score += 20
            elif est_rental <= budget_dec:
                score += 25
                reasons.append(f"Estimated rental ({est_rental:.2f}) fits within budget ({budget_dec:.2f}).")
            else:
                over_ratio = float(budget_dec) / max(float(est_rental), 1.0)
                score += max(0.0, 25.0 * over_ratio)
                warnings.append(f"Estimated rental ({est_rental:.2f}) exceeds budget ({budget_dec:.2f}).")

            # 3. Availability (25 pts)
            if target_date:
                blocked = HallAvailability.objects.filter(
                    hall=hall, date=target_date, status__in=["blocked", "maintenance"]
                )
                bookings = Booking.objects.filter(
                    hall=hall, event_date=target_date, status__in=["pending", "confirmed"]
                )
                if start_time_obj:
                    end_dt = datetime.combine(target_date, start_time_obj) + timedelta(hours=duration)
                    end_t = end_dt.time()
                    has_conflict = (
                        blocked.filter(start_time__lt=end_t, end_time__gt=start_time_obj).exists()
                        or bookings.filter(start_time__lt=end_t, end_time__gt=start_time_obj).exists()
                    )
                else:
                    has_conflict = blocked.count() >= 6 or bookings.count() >= 6

                if has_conflict:
                    is_available = False
                    warnings.append(f"Unavailable or conflicting slots on {target_date.isoformat()}.")
                else:
                    score += 25
                    reasons.append(f"Open availability on {target_date.isoformat()}.")
            else:
                score += 18
                reasons.append("General active availability (select a date to verify slot conflict).")

            # 4. Location (10 pts)
            if not area or area == "all":
                score += 8
            elif area in hall.location.lower() or area in hall.city.lower():
                score += 10
                reasons.append(f"Located in preferred area ({hall.location}).")
            else:
                score += 3
                warnings.append(f"Located in {hall.location} rather than '{area}'.")

            # 5. Facilities (10 pts)
            hall_facs = {f.lower() for f in (hall.facilities or [])}
            if not required_facilities:
                score += 8
            else:
                matched = [f for f in required_facilities if any(f in hf for hf in hall_facs)]
                missing = [f for f in required_facilities if f not in matched]
                score += 10.0 * (len(matched) / len(required_facilities))
                if matched:
                    reasons.append(f"Includes facilities: {', '.join(matched)}.")
                if missing:
                    warnings.append(f"Missing facilities: {', '.join(missing)}.")

            # 6. Sustainability (5 pts)
            if sustainability_pref:
                eco_pts = 5.0 * (hall.eco_score / 100.0)
                score += eco_pts
                reasons.append(f"Eco score {hall.eco_score}/100 ({hall.sustainability_info or 'Sustainable practices'}).")
            else:
                score += 3.5

            if not is_available:
                score = min(score, 59.0)

            hall_data = HallSerializer(hall, context={"request": request}).data
            scored.append({
                "hall": hall_data,
                "match_score": round(min(score, 100.0), 1),
                "is_available": is_available,
                "estimated_rental": str(est_rental.quantize(Decimal("0.01"))),
                "reasons": reasons,
                "warnings": warnings,
            })

        scored.sort(key=lambda item: (item["is_available"], item["match_score"]), reverse=True)
        return Response({"recommendations": scored})
