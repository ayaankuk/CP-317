# AFRS Sprint 01 Prototype

Minimal working model for CP317 Sprint 01 using Flask and SQLite.

## Features
1. Register and login with hashed passwords.
2. Search flights by origin, destination, and date.
3. Book a seat and view My Bookings.
4. Admin can add flights.

Demo accounts
- Admin: admin / admin123
- Traveler: demo / demo123

## Run
python3 -m venv .venv  
source .venv/bin/activate  
python3 -m pip install -r requirements.txt  
python app.py  
Open http://127.0.0.1:5000

## Screenshots to collect
- Register, Login, Search results, My Bookings, Admin Add Flight

## Notes
Compatible with Flask 3. Database initializes and seeds on startup.
