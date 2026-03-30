from app import db
from app.models import FlightData
from datetime import datetime
from sqlalchemy import func

def add_mock_flights():
    """Seed the database with mock flight data if empty."""
    if FlightData.query.count() > 0:
        return
        
    mock_data = [
        FlightData(flight_number='CA1829', airline='中国国航', departure_city='北京', arrival_city='上海', 
                    aircraft_type='A330', scheduled_departure=datetime(2026, 2, 25, 8, 30),
                    status='严重延误', delay_minutes=120, delay_reason='雷暴天气'),
        FlightData(flight_number='MU5102', airline='东方航空', departure_city='广州', arrival_city='北京', 
                    aircraft_type='B737', scheduled_departure=datetime(2026, 2, 25, 9, 15),
                    status='轻度晚点', delay_minutes=45, delay_reason='航空管制'),
        FlightData(flight_number='CZ3521', airline='南方航空', departure_city='深圳', arrival_city='成都', 
                    aircraft_type='A320', scheduled_departure=datetime(2026, 2, 25, 10, 0),
                    status='准点', delay_minutes=0, delay_reason='-'),
        FlightData(flight_number='HO1255', airline='吉祥航空', departure_city='上海', arrival_city='深圳', 
                    aircraft_type='A321', scheduled_departure=datetime(2026, 2, 25, 11, 20),
                    status='准点', delay_minutes=0, delay_reason='-'),
        FlightData(flight_number='HU7182', airline='海南航空', departure_city='成都', arrival_city='北京', 
                    aircraft_type='B787', scheduled_departure=datetime(2026, 2, 25, 14, 10),
                    status='取消', delay_minutes=0, delay_reason='机械故障')
    ]
    
    db.session.add_all(mock_data)
    db.session.commit()
    print("Mock flight data seeded successfully.")
