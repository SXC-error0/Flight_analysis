import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev_secret_key_for_flight_analysis')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(BASE_DIR, 'app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Third-party APIs
    OPENWEATHER_API_KEY = os.environ.get('OPENWEATHER_API_KEY', '')
    QWEATHER_API_KEY = os.environ.get('QWEATHER_API_KEY', '431cee63acf045388144ee9fedabf301')
    SENIVERSE_API_KEY = os.environ.get('SENIVERSE_API_KEY', 'SlCtXoReOsO5e21pJ')
    QWEN_API_KEY = os.environ.get('QWEN_API_KEY', '')
