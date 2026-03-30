import os
import requests
import json
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
import logging

from app import db
from app.models import FlightData

# Configure basic logging for the ETL process
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ETL_Scheduler")

# AviationStack API requires a registered API key
# Free tier supports HTTP only and 500 requests per month.
# Get your free key at: https://aviationstack.com/
AVIATIONSTACK_API_KEY = os.environ.get('AVIATIONSTACK_API_KEY', 'eb8095a7f1a06720fa0c9168302c09d7')
OPENWEATHER_API_KEY = os.environ.get('OPENWEATHER_API_KEY', '38cf9e2f6908381dd0069b820a40d58a') # Fallback if not in env

def translate_to_cn(text, is_airline=False):
    import re
    if not text: return '未知'
    
    cities = {
        'Beijing': '北京', 'Shanghai': '上海', 'Guangzhou': '广州', 'Shenzhen': '深圳',
        'Chengdu': '成都', 'Hangzhou': '杭州', 'Wuhan': '武汉', 'Xi an': '西安',
        'Chongqing': '重庆', 'Nanjing': '南京', 'Kunming': '昆明', 'Zhengzhou': '郑州',
        'Changsha': '长沙', 'Qingdao': '青岛', 'Xiamen': '厦门', 'Haikou': '海口',
        'Urumqi': '乌鲁木齐', 'Tianjin': '天津', 'Guiyang': '贵阳', 'Harbin': '哈尔滨',
        'Shenyang': '沈阳', 'Sanya': '三亚', 'Dalian': '大连', 'Jinan': '济南',
        'Fuzhou': '福州', 'Taiyuan': '太原', 'Nanchang': '南昌', 'Changchun': '长春',
        'Hong Kong': '香港', 'Macau': '澳门', 'Taipei': '台北', 'Kaohsiung': '高雄',
        'Hefei': '合肥', 'Nanning': '南宁', 'Yinchuan': '银川', 'Lanzhou': '兰州',
        'Tokyo': '东京', 'Seoul': '首尔', 'Osaka': '大阪', 'Singapore': '新加坡',
        'Bangkok': '曼谷', 'Kuala Lumpur': '吉隆坡', 'Dubai': '迪拜', 'London': '伦敦',
        'Paris': '巴黎', 'Frankfurt': '法兰克福', 'New York': '纽约', 'Los Angeles': '洛杉矶',
        'San Francisco': '旧金山', 'Sydney': '悉尼', 'Melbourne': '墨尔本', 'Auckland': '奥克兰',
        'Chicago': '芝加哥', 'Vancouver': '温哥华', 'Toronto': '多伦多', 'Jakarta': '雅加达',
        'Doha': '多哈', 'Istanbul': '伊斯坦布尔', 'Amsterdam': '阿姆斯特丹', 'Madrid': '马德里',
        'Rome': '罗马', 'Moscow': '莫斯科', 'Cairo': '开罗', 'Delhi': '新德里',
        'Brisbane': '布里斯班', 'Perth': '珀斯', 'Adelaide': '阿德莱德', 'Christchurch': '基督城',
        'Fiji': '斐济', 'Apia': '阿皮亚', 'Nadi': '楠迪', 'Manila': '马尼拉', 'Taipei City': '台北',
        'Kochi': '高知', 'Nagoya': '名古屋', 'Fukuoka': '福冈', 'Jeju': '济州',
        'Macao': '澳门', 'Phuket': '普吉岛', 'Chiang Mai': '清迈', 'Hanoi': '河内',
        'Ho Chi Minh City': '胡志明市', 'Penang': '槟城', 'Colombo': '科伦坡'
    }
    
    airlines = {
        'Air China': '中国国航', 'China Eastern Airlines': '东方航空',
        'China Southern Airlines': '南方航空', 'Hainan Airlines': '海南航空',
        'Shenzhen Airlines': '深圳航空', 'Sichuan Airlines': '四川航空',
        'Xiamen Airlines': '厦门航空', 'Shandong Airlines': '山东航空',
        'Spring Airlines': '春秋航空', 'Juneyao Airlines': '吉祥航空',
        'Emirates': '阿联酋航空', 'Qantas': '澳洲航空', 'Fiji Airways': '斐济航空',
        'National Jet Express': '国家喷气快线', 'Singapore Airlines': '新航',
        'Cathay Pacific': '国泰航空', 'All Nippon Airways': '全日空',
        'Japan Airlines': '日航', 'Korean Air': '大韩航空',
        'Asiana Airlines': '韩亚航空', 'United Airlines': '美联航',
        'Delta Air Lines': '达美航空', 'American Airlines': '美国航空',
        'Air France': '法航', 'Lufthansa': '汉莎航空', 'British Airways': '英航',
        'Qatar Airways': '卡塔尔航空', 'Etihad Airways': '阿提哈德航空',
        'Jetstar': '捷星航空', 'Virgin Australia': '维珍澳洲', 'Air New Zealand': '新西兰航空',
        'Thai Airways': '泰航', 'Malaysia Airlines': '马航', 'Garuda Indonesia': '印尼鹰航',
        'Vietnam Airlines': '越航', 'Philippine Airlines': '菲航', 'EVA Air': '长荣航空',
        'China Airlines': '中华航空', 'AirAsia': '亚航', 'Cebu Pacific': '宿雾太平洋'
    }
    
    if is_airline:
        for eng, chn in airlines.items():
            if eng.lower() in text.lower(): return chn
        return text.replace('Airlines', '航空').replace('Airways', '航空').replace('Air ', '航空')
        
    translated = text
    # 移除可能干扰匹配的后缀
    clean_text = text.replace(' International Airport', '').replace(' Airport', '').strip()
    
    for eng, chn in cities.items():
        if eng.lower() in clean_text.lower():
            return chn
            
    translated = clean_text.replace('International Airport', '国际机场').replace('Airport', '机场')
    return translated

def fetch_live_flights(app, start_date=None, end_date=None):
    """
    Background job to fetch real-time or historical flight data and persist to the database.
    This job needs the Flask application context to interact with the database.
    """
    with app.app_context():
        logger.info(f"[{datetime.now()}] Starting ETL job: Fetching flights from AviationStack (Start: {start_date}, End: {end_date})...")
        
        if AVIATIONSTACK_API_KEY == 'demo_key_please_replace':
             logger.warning("No valid API Key found! ETL job stopped to prevent junk data.")
             return 0
             
        try:
            # AviationStack free tier `flights` endpoint provides active real-time data.
            # True historical data is often locked behind paid tiers, but we attempt to 
            # pass historical date parameters if requested by the user just in case.
            url = 'http://api.aviationstack.com/v1/flights'
            params = {
                'access_key': AVIATIONSTACK_API_KEY,
                'limit': 100 # Adjust up to 100 for free tier per request
            }
            
            if start_date and end_date:
                # Historical parameters if requested by user
                logger.info(f"Attempting historical data fetch range: {start_date} to {end_date}")
                params['flight_date'] = start_date # Format YYYY-MM-DD
            
            response = requests.get(url, params=params, timeout=15)
            
            # Surface specific API errors instead of generic Network errors
            if response.status_code != 200:
                try:
                    err_data = response.json()
                    err_msg = err_data.get('error', {}).get('info', response.text)
                except:
                    err_msg = response.text
                raise Exception(f"API 拒绝提供该查询权限（状态码 {response.status_code}）: {err_msg}")
            
            data = response.json()
            
            if 'error' in data:
                 err_msg = data['error'].get('info', 'Unknown Error')
                 logger.error(f"API Error Response: {err_msg}")
                 raise Exception(f"AviationStack API 内部限制: {err_msg}")

            flights_fetched = data.get('data', [])
            inserted_count = 0
            
            for f in flights_fetched:
                # Extract relevant fields, handling missing structured data gracefully
                flight_no = f.get('flight', {}).get('iata') or f.get('flight', {}).get('icao') or 'Unknown'
                airline_raw = f.get('airline', {}).get('name') or 'Unknown Airline'
                airline = translate_to_cn(airline_raw, is_airline=True)
                
                # 改进提取逻辑，优先从机场名解析城市以避免时区推导不准
                dep_apt_raw = f.get('departure', {}).get('airport') or 'Unknown'
                dep_tz = f.get('departure', {}).get('timezone') or ''
                
                # 尝试从机场名解析城市名 (例如 "Beijing Capital" -> "Beijing")
                dep_city_guess = dep_apt_raw.split(' ')[0] if dep_apt_raw != 'Unknown' else ''
                dep_city_raw = dep_city_guess if dep_city_guess else (dep_tz.split('/')[-1].replace('_', ' ') if dep_tz else 'Unknown')
                
                dep_city = translate_to_cn(dep_city_raw)
                dep_apt = translate_to_cn(dep_apt_raw)
                
                arr_apt_raw = f.get('arrival', {}).get('airport') or 'Unknown'
                arr_tz = f.get('arrival', {}).get('timezone') or ''
                
                arr_city_guess = arr_apt_raw.split(' ')[0] if arr_apt_raw != 'Unknown' else ''
                arr_city_raw = arr_city_guess if arr_city_guess else (arr_tz.split('/')[-1].replace('_', ' ') if arr_tz else 'Unknown')
                
                arr_city = translate_to_cn(arr_city_raw)
                arr_apt = translate_to_cn(arr_apt_raw)
               
                status_raw = f.get('flight_status', 'unknown')
                
                # Estimate delay from scheduled vs estimated departure times if provided by API
                delay_minutes = 0
                delay_reason = '-'
                
                dep_scheduled = f.get('departure', {}).get('scheduled')
                dep_estimated = f.get('departure', {}).get('estimated')
                
                dt_scheduled = None
                
                if dep_scheduled:
                     try:
                         # API returns ISO8601 strings
                         # Sometimes it has a Z or offset, make it naive for SQLite mapping
                         dt_scheduled_str = dep_scheduled.replace('Z', '+00:00')
                         dt_scheduled = datetime.fromisoformat(dt_scheduled_str).replace(tzinfo=None)
                         if dep_estimated:
                             dt_estimated_str = dep_estimated.replace('Z', '+00:00')
                             dt_estimated = datetime.fromisoformat(dt_estimated_str).replace(tzinfo=None)
                             # Calculate delay
                             if dt_estimated > dt_scheduled:
                                 delay_delta = dt_estimated - dt_scheduled
                                 delay_minutes = int(delay_delta.total_seconds() / 60)
                     except Exception as dt_err:
                         logger.warning(f"Error parsing date times for {flight_no}: {dt_err}")

                
                # Map standard AviationStack statuses to our UI badges
                mapped_status = '准点'
                if delay_minutes > 60:
                     mapped_status = '严重延误'
                     delay_reason = '系统推测(延误超一小时)'
                elif delay_minutes > 15:
                     mapped_status = '轻度晚点'
                     delay_reason = '系统推测'
                elif status_raw == 'cancelled':
                     mapped_status = '取消'
                
                
                # Upsert / Insert logic (prevent endless duplicates if possible)
                # For this demo, let's just insert standard flights so they show up on the analysis page
                new_flight = FlightData(
                    flight_number=str(flight_no),
                    airline=str(airline),
                    departure_city=str(dep_city),
                    arrival_city=str(arr_city),
                    departure_airport=str(dep_apt),
                    arrival_airport=str(arr_apt),
                    status=mapped_status,
                    delay_minutes=delay_minutes,
                    delay_reason=delay_reason,
                    scheduled_departure=dt_scheduled
                )
                
                db.session.add(new_flight)
                inserted_count += 1
                
            db.session.commit()
            logger.info(f"ETL Complete: Successfully fetched and inserted {inserted_count} live active flights from API.")
            return inserted_count
            
        except requests.exceptions.RequestException as req_e:
            logger.error(f"Network error connecting to AviationStack API: {req_e}")
            db.session.rollback()
            raise Exception("服务器自身发起网络连接失败或超时，请检查外网连通性")
        except Exception as e:
            logger.error(f"Unexpected error in ETL job: {e}")
            db.session.rollback()
            raise e

def _simulate_api_response():
    """Mock ETL data generator when user has no API key."""
    from app.models import FlightData
    import random
    from datetime import timedelta
    
    logger.info("Injecting simulated real-time data due to missing API key...")
    cities = ['东京', '首尔', '悉尼', '伦敦', '巴黎', '纽约', '新加坡', '吉隆坡', '曼谷']
    airlines = ['全日空(ANA)', '大韩航空', '美联航', '新加坡航空', '汉莎航空', '国泰航空']
    
    status_choices = [('准点', 0, '-'), ('轻度晚点', 35, '流量控制'), ('严重延误', 150, '目的地恶劣天气'), ('取消', 0, '机械故障')]
    
    for _ in range(3): # Inject 3 random flights every time the job runs
        sc, dly, rsn = random.choices(status_choices, weights=[70, 15, 10, 5], k=1)[0]
        
        sim_flight = FlightData(
            flight_number=f"{random.choice(['AA','SQ','JH','KE','UA'])}{random.randint(100, 9999)}",
            airline=random.choice(airlines),
            departure_city=random.choice(cities),
            arrival_city=random.choice(['北京', '上海', '广州']),
            scheduled_departure=datetime.now() + timedelta(hours=random.randint(1, 12)),
            status=sc,
            delay_minutes=dly,
            delay_reason=rsn
        )
        db.session.add(sim_flight)
    db.session.commit()
    logger.info("Successfully injected 3 simulated background records.")
    return 3


def fetch_airport_weather(app):
    """
    Fetch current weather for major hub cities using Seniverse (心知天气) V3 API.
    """
    from app.models import WeatherData
    from app import db
    from config import Config
    import requests
    
    # Target hub cities for weather monitoring
    cities = ['北京', '上海', '广州', '深圳', '成都', '昆明']
    
    api_key = Config.SENIVERSE_API_KEY
    if not api_key:
        logger.warning("Seniverse API Key is empty! Skipping weather fetch.")
        return

    logger.info("Starting real-time weather data fetch from Seniverse V3 API...")
    
    with app.app_context():
        for city in cities:
            try:
                # Seniverse V3 Now Weather API
                url = "https://api.seniverse.com/v3/weather/now.json"
                params = {
                    'key': api_key,
                    'location': city,
                    'language': 'zh-Hans',
                    'unit': 'c'
                }
                res = requests.get(url, params=params, timeout=10)
                if res.status_code == 200:
                    data = res.json()
                    results = data.get('results', [])
                    if results:
                        now = results[0].get('now', {})
                        # Map Seniverse fields to our WeatherData model
                        new_weather = WeatherData(
                            city=city,
                            temperature=float(now.get('temperature', 0)),
                            humidity=float(now.get('humidity', 0)) if now.get('humidity') else 60.0, # Fallback
                            wind_speed=float(now.get('wind_speed', 0)) / 3.6 if now.get('wind_speed') else 2.0,
                            visibility=10.0, # Default visibility for free tier
                            weather_condition=now.get('text', '晴')
                        )
                        db.session.add(new_weather)
                        logger.info(f"Weather updated for {city} (Seniverse)")
                    else:
                        logger.error(f"Seniverse API returned empty results for {city}")
                else:
                    logger.error(f"HTTP Error {res.status_code} for {city}: {res.text}")
            except Exception as e:
                logger.error(f"Failed to fetch weather for {city}: {e}")
        
        db.session.commit()

def init_scheduler(app):
    """
    Initializes the Advanced Python Scheduler (APScheduler).
    """
    scheduler = BackgroundScheduler(daemon=True)
    # Run the ETL job every 30 minutes in the background
    scheduler.add_job(func=fetch_live_flights, args=[app], trigger="interval", minutes=30, id="live_flight_etl_job")
    # Fetch weather every 60 mins
    scheduler.add_job(func=fetch_airport_weather, args=[app], trigger="interval", minutes=60, id="airport_weather_job")
    
    scheduler.start()
    logger.info("Background APscheduler started. ETL job scheduled to run every 30 mins.")
    # Immediate run to ensure data for dashboard
    fetch_airport_weather(app)
