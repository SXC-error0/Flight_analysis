from app.extensions import db
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

from flask_login import UserMixin

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True)
    email = db.Column(db.String(120), index=True, unique=True)
    password_hash = db.Column(db.String(256)) # Increased for modern hashing
    role = db.Column(db.String(20), default='user') # 'user' or 'admin'
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class FlightData(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    flight_number = db.Column(db.String(20), index=True) # 航班班次
    airline = db.Column(db.String(50)) # 航空公司
    departure_city = db.Column(db.String(50), index=True) # 出发城市
    arrival_city = db.Column(db.String(50), index=True) # 到达城市
    departure_airport = db.Column(db.String(50))
    arrival_airport = db.Column(db.String(50))
    aircraft_type = db.Column(db.String(50)) # 机型
    distance = db.Column(db.Float) # 里程(公里)
    
    scheduled_departure = db.Column(db.DateTime) # 计划起飞时间
    actual_departure = db.Column(db.DateTime) # 实际起飞时间
    scheduled_arrival = db.Column(db.DateTime) # 计划降落时间
    actual_arrival = db.Column(db.DateTime) # 实际降落时间
    
    status = db.Column(db.String(20)) # 状态：准点、延误、取消等
    delay_minutes = db.Column(db.Integer, default=0) # 延误时长(分钟)
    delay_reason = db.Column(db.String(100)) # 延误原因
    
    price = db.Column(db.Float) # 价格
    
class WeatherData(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(50), index=True)
    record_time = db.Column(db.DateTime, default=datetime.utcnow)
    temperature = db.Column(db.Float)
    humidity = db.Column(db.Float)
    wind_speed = db.Column(db.Float)
    visibility = db.Column(db.Float) # 能见度
    weather_condition = db.Column(db.String(50)) # 比如 Rain, Clear
    
class PredictionLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    query_time = db.Column(db.DateTime, default=datetime.utcnow)
    flight_number = db.Column(db.String(20))
    predicted_delay_prob = db.Column(db.Float)
    predicted_delay_minutes = db.Column(db.Integer)

class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(20), default='public') # 'public' or 'email'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    is_active = db.Column(db.Boolean, default=True)
