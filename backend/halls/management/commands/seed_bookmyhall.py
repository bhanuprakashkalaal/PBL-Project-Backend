from datetime import time
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from halls.models import Hall

User = get_user_model()

class Command(BaseCommand):
    help = "Seed initial BookMyHall halls and demo accounts"

    def handle(self, *args, **options):
        admin_email = "admin@bookmyhall.local"
        if not User.objects.filter(email=admin_email).exists():
            User.objects.create_superuser(
                email=admin_email,
                password="AdminPass123!",
                full_name="CivicSpace Admin",
                phone_number="+91 98000 00001",
                role="admin",
            )

        cust_email = "customer@bookmyhall.local"
        if not User.objects.filter(email=cust_email).exists():
            User.objects.create_user(
                email=cust_email,
                password="CustomerPass123!",
                full_name="Ananya Rao",
                phone_number="+91 98000 00002",
                role="customer",
            )

        halls_data = [
            {
                "name": "Riverside Community Centre",
                "location": "Indiranagar",
                "address": "42 12th Main, Indiranagar",
                "city": "Bengaluru",
                "capacity": 350,
                "hourly_price": Decimal("4500.00"),
                "min_booking_hours": 3,
                "opening_time": time(7, 0),
                "closing_time": time(23, 0),
                "facilities": ["AC", "Stage", "Sound System", "Parking", "Catering Kitchen"],
                "accessibility_info": "Step-free ramp, elevator access, accessible restrooms",
                "sustainability_info": "Solar rooftop array, rainwater harvesting, zero single-use plastic",
                "eco_score": 92,
                "image_url_fallback": "assets/images/riverside-centre.png",
                "description": "Spacious daylight-filled civic hall suited for weddings, seminars, and cultural gatherings.",
            },
            {
                "name": "Sahyadri Banquet & Seminar Hall",
                "location": "Jayanagar",
                "address": "18 4th Block, Jayanagar",
                "city": "Bengaluru",
                "capacity": 220,
                "hourly_price": Decimal("3200.00"),
                "min_booking_hours": 2,
                "opening_time": time(8, 0),
                "closing_time": time(22, 0),
                "facilities": ["Projector", "AC", "Wi-Fi", "Green Room", "Parking"],
                "accessibility_info": "Ground-floor entry, wide aisles, tactile signage",
                "sustainability_info": "LED lighting, greywater recycling, local organic caterer tie-ups",
                "eco_score": 86,
                "image_url_fallback": "assets/images/sahyadri-hall.png",
                "description": "Versatile auditorium and banquet space ideal for workshops, workshops/seminars, and community assemblies.",
            },
            {
                "name": "Lotus Open Pavilion",
                "location": "Malleshwaram",
                "address": "9 Sampige Road, Malleshwaram",
                "city": "Bengaluru",
                "capacity": 500,
                "hourly_price": Decimal("6000.00"),
                "min_booking_hours": 4,
                "opening_time": time(6, 30),
                "closing_time": time(23, 30),
                "facilities": ["Garden Courtyard", "Stage", "Sound System", "Valet Parking", "Catering Kitchen"],
                "accessibility_info": "Paved pathways, wheelchair ramps, reserved accessible parking",
                "sustainability_info": "Native tree canopy, compostable waste stations, solar-assisted lighting",
                "eco_score": 95,
                "image_url_fallback": "assets/images/lotus-pavilion.png",
                "description": "Large courtyard and hall complex built for celebrations, exhibitions, and neighborhood festivals.",
            },
        ]

        for item in halls_data:
            Hall.objects.get_or_create(
                name=item["name"],
                defaults=item,
            )

        self.stdout.write(self.style.SUCCESS("Seeded BookMyHall demo users and halls."))
