from flask import Blueprint, render_template, request, jsonify, abort
from flask_login import login_required, current_user
from app import db
from app.models import FlightData, User
import os
import json
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut

bp = Blueprint('main', __name__)

# --- Geocoding Cache Logic ---
GEO_CACHE_PATH = os.path.join(os.path.abspath(os.path.dirname(__file__)), '..', 'data', 'geo_cache.json')
if not os.path.exists(os.path.dirname(GEO_CACHE_PATH)):
    os.makedirs(os.path.dirname(GEO_CACHE_PATH), exist_ok=True)

def load_geo_cache():
    if os.path.exists(GEO_CACHE_PATH):
        try:
            with open(GEO_CACHE_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_geo_cache(cache):
    with open(GEO_CACHE_PATH, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False, indent=4)

geo_cache = load_geo_cache()
geolocator = Nominatim(user_agent="flight_delay_analyser")

def get_coords(location_name):
    if not location_name:
        return None
    
    # Check cache first
    if location_name in geo_cache:
        return geo_cache[location_name]
    
    # Try geocoding
    try:
        # Append "China" or "Airport" to help the search if needed, but simple name is usually enough for Nominatim
        location = geolocator.geocode(location_name, timeout=10)
        if location:
            coords = [location.longitude, location.latitude]
            geo_cache[location_name] = coords
            save_geo_cache(geo_cache)
            return coords
    except (GeocoderTimedOut, Exception) as e:
        print(f"Geocoding error for {location_name}: {e}")
    
    return None

def get_dashboard_payload():
    from sqlalchemy import func
    from app import db
    from app.models import FlightData, WeatherData
    import datetime

    # --- 1. Top KPI Metrics ---
    total_flights = db.session.query(FlightData).count()
    delayed_flights = db.session.query(FlightData).filter(FlightData.delay_minutes > 15).count()
    delay_rate = f"{round((delayed_flights / total_flights * 100) if total_flights else 0, 1)}%"
    avg_delay_result = db.session.query(func.avg(FlightData.delay_minutes)).scalar()
    avg_delay_min = round(avg_delay_result or 0)

    stats = {
        'total_flights': total_flights,
        'delayed_flights': delayed_flights,
        'delay_rate': delay_rate,
        'avg_delay_min': avg_delay_min
    }

    # --- 2. Live Delay Warning Wall ---
    delay_wall_query = db.session.query(FlightData).filter(
        FlightData.delay_minutes > 15
    ).order_by(FlightData.scheduled_departure.desc()).limit(15).all()
    
    now = datetime.datetime.now()
    delay_wall = []
    for f in delay_wall_query:
        diff = now - (f.scheduled_departure or now)
        minutes_ago = int(diff.total_seconds() / 60)
        time_str = f"{minutes_ago}分钟前" if minutes_ago >= 0 else "刚刚"
        
        delay_wall.append({
            'flight_no': f.flight_number,
            'time_ago': time_str,
            'dep': f.departure_airport or f.departure_city,
            'arr': f.arrival_airport or f.arrival_city,
            'reason': f.delay_reason if f.delay_reason and f.delay_reason != '-' else '流量控制或天气原因',
            'delay_min': f.delay_minutes
        })

    # --- 3. 3D Flight Flow Map Coordinates ---
    routes = db.session.query(FlightData.departure_city, FlightData.arrival_city).distinct().all()
    map_coords = []
    for dep, arr in routes:
         dep_coord = get_coords(dep)
         arr_coord = get_coords(arr)
         if dep_coord and arr_coord and dep_coord != arr_coord:
            map_coords.append([dep_coord, arr_coord])
            
    if len(map_coords) < 3:
        map_coords = [
            [[116.40, 39.90], [121.47, 31.23]], [[113.26, 23.12], [116.40, 39.90]],
            [[104.06, 30.67], [121.47, 31.23]]
        ]

    # --- 4. Weather Radar Chart & Details ---
    radar_cities = ['北京', '上海', '广州', '深圳', '成都', '昆明']
    radar_stats = []
    radar_details = []
    
    # Weather icon mapping
    weather_icons = {
        '晴': 'bi-sun', '阴': 'bi-cloud', '多云': 'bi-cloud-sun', 
        '雨': 'bi-cloud-rain', '阵雨': 'bi-cloud-drizzle', '雷阵雨': 'bi-cloud-lightning',
        '雪': 'bi-cloud-snow', '雾': 'bi-cloud-haze', '霾': 'bi-cloud-haze2'
    }

    for city in radar_cities:
        w_record = WeatherData.query.filter_by(city=city).order_by(WeatherData.record_time.desc()).first()
        if w_record:
            severity = 100 - w_record.visibility if w_record.visibility else 20
            # Build detail text
            icon = 'bi-cloud'
            for key, val in weather_icons.items():
                if key in w_record.weather_condition:
                    icon = val
                    break
            
            radar_details.append({
                'city': city,
                'condition': w_record.weather_condition,
                'icon': icon,
                'temp': f"{w_record.temperature}°C",
                'wind': f"{round(w_record.wind_speed, 1)}m/s",
                'vis': f"{w_record.visibility}km"
            })
        else:
            city_delay = db.session.query(func.avg(FlightData.delay_minutes)).filter(FlightData.departure_city.like(f"%{city}%")).scalar() or 0
            severity = min(100, int((city_delay / 60) * 100) + 20)
            radar_details.append({
                'city': city,
                'condition': '数据采集开启中',
                'icon': 'bi-arrow-repeat',
                'temp': '--',
                'wind': '--',
                'vis': '--'
            })
        radar_stats.append(int(severity))

    # --- 5. Global Delay Attribution (Pie Chart) ---
    reason_query = db.session.query(
        FlightData.delay_reason,
        func.count(FlightData.id).label('count')
    ).filter(FlightData.delay_minutes > 15).group_by(FlightData.delay_reason).all()
    
    reason_stats = []
    colors = ['#e84118', '#e1b12c', '#00a8ff', '#9c88ff', '#44bd32', '#7f8c8d']
    for i, row in enumerate(reason_query):
        name = row.delay_reason if row.delay_reason and row.delay_reason != '-' else '其他/未知'
        reason_stats.append({
            'name': name,
            'value': row.count,
            'itemStyle': {'color': colors[i % len(colors)]}
        })
    
    if not reason_stats:
        reason_stats = [{'name': '暂无严重延误数据', 'value': 1, 'itemStyle': {'color': '#7f8c8d'}}]

    # --- 6. 3D Globe City Labels ---
    city_coords = [
        {'name': '北京', 'value': [116.40, 39.90]},
        {'name': '上海', 'value': [121.47, 31.23]},
        {'name': '广州', 'value': [113.26, 23.12]},
        {'name': '深圳', 'value': [114.05, 22.54]},
        {'name': '成都', 'value': [104.06, 30.67]},
        {'name': '昆明', 'value': [102.71, 25.04]},
        {'name': '西安', 'value': [108.94, 34.27]},
        {'name': '重庆', 'value': [106.55, 29.56]},
        {'name': '杭州', 'value': [120.15, 30.27]}
    ]

    return {
        'stats': stats,
        'delay_wall': delay_wall,
        'map_coords': map_coords,
        'radar_cities': radar_cities,
        'radar_stats': radar_stats,
        'radar_details': radar_details,
        'reason_stats': reason_stats,
        'city_coords': city_coords
    }

@bp.route('/')
@login_required
def dashboard():
    payload = get_dashboard_payload()
    return render_template('dashboard.html', **payload)

@bp.route('/api/dashboard_data')
def dashboard_api():
    return jsonify(get_dashboard_payload())


@bp.route('/analysis')
@login_required
def analysis():
    from app import db
    from sqlalchemy import func
    
    # --- Dynamic Filters Fetching ---
    all_cities = db.session.query(FlightData.departure_city).distinct().all()
    dep_cities = sorted([c[0] for c in all_cities if c[0]])
    
    all_arr_cities = db.session.query(FlightData.arrival_city).distinct().all()
    arr_cities = sorted([c[0] for c in all_arr_cities if c[0]])
    
    all_airlines = db.session.query(FlightData.airline).distinct().all()
    airlines = sorted([a[0] for a in all_airlines if a[0]])

    query = FlightData.query
    
    # Handle filters
    flight_no = request.args.get('flight_no')
    dep_city = request.args.get('dep_city')
    arr_city = request.args.get('arr_city')
    airline = request.args.get('airline')
    
    if flight_no:
        query = query.filter(FlightData.flight_number.ilike(f"%{flight_no}%"))
    if dep_city:
        query = query.filter(FlightData.departure_city.ilike(f"%{dep_city}%"))
    if arr_city:
        query = query.filter(FlightData.arrival_city.ilike(f"%{arr_city}%"))
    if airline:
        query = query.filter(FlightData.airline.ilike(f"%{airline}%"))
        
    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 5
    pagination = query.order_by(FlightData.scheduled_departure.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    # --- Dynamic Chart Data Aggregations ---
    from sqlalchemy import func
    import datetime
    from app import db
    
    # 1. 全国机场准点率概览排行榜 (Top 5 Departure Airports)
    top_airports = db.session.query(
        FlightData.departure_city,
        func.count(FlightData.id).label('total')
    ).group_by(FlightData.departure_city).order_by(func.count(FlightData.id).desc()).limit(5).all()
    
    airport_stats = {'names': [], 'on_time': [], 'delayed': []}
    for city, _ in top_airports:
        on_time = db.session.query(FlightData).filter(FlightData.departure_city == city, FlightData.delay_minutes <= 15).count()
        delayed = db.session.query(FlightData).filter(FlightData.departure_city == city, FlightData.delay_minutes > 15).count()
        airport_stats['names'].append(city)
        airport_stats['on_time'].append(on_time)
        airport_stats['delayed'].append(delayed)
        
    # Reverse for Echarts bar chart order (bottom to top)
    airport_stats['names'].reverse()
    airport_stats['on_time'].reverse()
    airport_stats['delayed'].reverse()
    
    # 2. 24小时延误趋势分析折线图
    # Get flights from the last 24 hours based on scheduled departure
    now = datetime.datetime.now()
    twenty_four_hours_ago = now - datetime.timedelta(hours=24)
    
    # In SQLite, group by hour using strftime
    trend_query = db.session.query(
        func.strftime('%H:00', FlightData.scheduled_departure).label('hour'),
        func.count(FlightData.id).label('total'),
        func.sum(db.case((FlightData.delay_minutes > 15, 1), else_=0)).label('delayed')
    ).filter(
        FlightData.scheduled_departure >= twenty_four_hours_ago
    ).group_by('hour').order_by('hour').all()
    
    trend_stats = {'hours': [], 'delay_rates': []}
    for row in trend_query:
        if row.hour: # sometimes date can be None
            trend_stats['hours'].append(row.hour)
            rate = round((row.delayed / row.total) * 100, 1) if row.total > 0 else 0
            trend_stats['delay_rates'].append(rate)
            
    # Fallback if no data in last 24h
    if not trend_stats['hours']:
        trend_stats = {'hours': ['00:00', '04:00', '08:00', '12:00', '16:00', '20:00', '24:00'], 'delay_rates': [0, 0, 0, 0, 0, 0, 0]}
        
    # 3. 航空公司航班数量与延误散点气泡分布 (Scatter Plot)
    airline_stats_query = db.session.query(
        FlightData.airline,
        func.count(FlightData.id).label('total_flights'),
        func.avg(FlightData.delay_minutes).label('avg_delay'),
        func.sum(db.case((FlightData.delay_minutes > 15, 1), else_=0)).label('delayed_count')
    ).group_by(FlightData.airline).all()

    scatter_stats = []
    for row in airline_stats_query:
        if row.airline and row.airline != 'Unknown Airline' and row.airline != 'Unknown':
            total = row.total_flights
            avg_delay = round(row.avg_delay or 0, 1)
            # bubble size: dynamic based on volume of delayed flights, bounded 10-80
            bubble_size = max(15, min(70, 15 + (row.delayed_count or 0) * 3)) 
            scatter_stats.append([total, avg_delay, round(bubble_size, 1), row.airline])
            
    if not scatter_stats:
        scatter_stats = [[1500, 35, 60, '中国国航'], [1200, 42, 70, '东方航空']]

    return render_template('analysis.html', 
        flights=pagination.items, 
        pagination=pagination, 
        airport_stats=airport_stats, 
        trend_stats=trend_stats, 
        scatter_stats=scatter_stats,
        dep_cities=dep_cities,
        arr_cities=arr_cities,
        airlines=airlines
    )

@bp.route('/api/flights/export')
def export_flights():
    """Mock endpoint to simulate Excel export based on current filters."""
    import pandas as pd
    from io import BytesIO
    from flask import send_file
    
    # In a real app we'd apply the same filters here.
    from app.models import FlightData
    flights = FlightData.query.all()
    
    data = [{
        '航班班次': f.flight_number,
        '航空公司': f.airline,
        '出发城市': f.departure_city,
        '到达城市': f.arrival_city,
        '状态': f.status,
        '延误时长': f.delay_minutes
    } for f in flights]
    
    df = pd.DataFrame(data)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='FlightData')
    
    output.seek(0)
    return send_file(output, download_name="flight_export.xlsx", as_attachment=True)

@bp.route('/api/flights/import', methods=['POST'])
def import_flights():
    """Endpoint to handle CSV file uploads and import flight data into the database."""
    from app import db
    from app.models import FlightData
    import pandas as pd
    from datetime import datetime

    if 'file' not in request.files:
        return jsonify({'error': 'No file part in request'}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
        
    is_csv = file.filename.endswith('.csv')
    is_excel = file.filename.endswith('.xlsx') or file.filename.endswith('.xls')
    
    if not (is_csv or is_excel):
        return jsonify({'error': 'Only CSV or Excel files (.xlsx, .xls) are allowed'}), 400

    try:
        if is_csv:
            df = pd.read_csv(file)
        else:
            df = pd.read_excel(file)
        
        column_mapping = {
            '航班班次': 'flight_number',
            '航空公司': 'airline',
            '出发城市': 'departure_city',
            '到达城市': 'arrival_city',
            '状态': 'status',
            '延误时长': 'delay_minutes'
        }
        
        # Check if required basic columns exist
        missing_cols = [col for col in ['航班班次', '航空公司', '出发城市', '到达城市'] if col not in df.columns]
        if missing_cols:
            return jsonify({'error': f'Missing required columns in CSV: {", ".join(missing_cols)}'}), 400

        imported_count = 0
        for _, row in df.iterrows():
            # Check if flight already exists to prevent simple duplicates (optional logic)
            # For simplicity, we just insert.
            
            flight = FlightData(
                flight_number=str(row.get('航班班次', '')),
                airline=str(row.get('航空公司', '')),
                departure_city=str(row.get('出发城市', '')),
                arrival_city=str(row.get('到达城市', '')),
                status=str(row.get('状态', '未知')),
                delay_minutes=int(row.get('延误时长', 0)) if pd.notna(row.get('延误时长')) else 0
            )
            
            # Handle dates if present
            if '计划起飞时间' in df.columns and pd.notna(row['计划起飞时间']):
                try:
                    flight.scheduled_departure = pd.to_datetime(row['计划起飞时间'])
                except:
                    pass
                    
            if '延误原因' in df.columns:
                flight.delay_reason = str(row['延误原因'])
                
            db.session.add(flight)
            imported_count += 1
            
        db.session.commit()
        return jsonify({'message': 'Import successful', 'imported_count': imported_count})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to process file: {str(e)}'}), 500

@bp.route('/api/etl/trigger', methods=['POST'])
def trigger_etl():
    """Manually trigger the background AviationStack grab job."""
    from app.services.etl_scheduler import fetch_live_flights
    from flask import current_app, request
    
    start_date = request.args.get('start')
    end_date = request.args.get('end')
    
    try:
        # Pass the app object so the DB context works inside the worker
        count = fetch_live_flights(current_app._get_current_object(), start_date=start_date, end_date=end_date)
        if count == 0:
            return jsonify({'status': 'warning', 'message': 'API 调用成功，但未返回任何符合条件的航班数据。如果您选择了历史日期，可能是因为免费版 API 权限受限，只允许抓取当前实时 Active 数据。'})
        return jsonify({'status': 'success', 'message': f'数据抓取成功！本次为您抓取并保存了 {count} 条最新的航班数据记录作为历史留存。'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': f'执行失败: {str(e)}'}), 500

@bp.route('/delayed_flights')
@login_required
def delayed_flights():
    from app import db
    from sqlalchemy import func
    
    # 1. Base Query: Only delayed flights (>15 min)
    query = FlightData.query.filter(FlightData.delay_minutes > 15)
    
    # --- Filters ---
    flight_no = request.args.get('flight_no')
    dep_city = request.args.get('dep_city')
    arr_city = request.args.get('arr_city')
    
    if flight_no:
        query = query.filter(FlightData.flight_number.ilike(f"%{flight_no}%"))
    if dep_city:
        query = query.filter(FlightData.departure_city.ilike(f"%{dep_city}%"))
    if arr_city:
        query = query.filter(FlightData.arrival_city.ilike(f"%{arr_city}%"))
        
    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 5
    pagination = query.order_by(FlightData.scheduled_departure.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    # --- Visualization Data ---
    # 1. Delay Reason Distribution (Pie Chart)
    reason_query = db.session.query(
        FlightData.delay_reason,
        func.count(FlightData.id).label('count')
    ).filter(FlightData.delay_minutes > 15).group_by(FlightData.delay_reason).all()
    
    reason_stats = []
    colors = ['#e84118', '#e1b12c', '#00a8ff', '#9c88ff', '#44bd32', '#7f8c8d']
    for i, row in enumerate(reason_query):
        name = row[0] if row[0] and row[0] != '-' else '其他/未知'
        reason_stats.append({
            'name': name,
            'value': int(row[1]),
            'itemStyle': {'color': colors[i % len(colors)]}
        })
    
    if not reason_stats:
        reason_stats = [{'name': '暂无严重延误数据', 'value': 1, 'itemStyle': {'color': '#7f8c8d'}}]

    # 2. Avg Delay by Airline (Bar Chart)
    airline_delay_query = db.session.query(
        FlightData.airline,
        func.avg(FlightData.delay_minutes).label('avg_delay')
    ).filter(FlightData.delay_minutes > 15).group_by(FlightData.airline).order_by(func.avg(FlightData.delay_minutes).desc()).limit(8).all()
    
    airline_stats = {
        'names': [str(r[0]) for r in airline_delay_query if r[0]],
        'chart_values': [round(float(r[1] or 0), 1) for r in airline_delay_query if r[0]]
    }

    # Helper for dropdowns
    all_dep_cities = db.session.query(FlightData.departure_city).distinct().all()
    dep_cities = sorted([c[0] for c in all_dep_cities if c[0]])
    all_arr_cities = db.session.query(FlightData.arrival_city).distinct().all()
    arr_cities = sorted([r[0] for r in all_arr_cities if r[0]])

    return render_template('delayed_flights.html', 
        flights=pagination.items, 
        pagination=pagination,
        reason_stats=reason_stats,
        airline_stats=airline_stats,
        dep_cities=dep_cities,
        arr_cities=arr_cities
    )

@bp.route('/weather_delays')
@login_required
def weather_delays():
    from app import db
    from sqlalchemy import func
    import datetime
    
    # 1. Base Query: Only weather delayed flights
    # Note: Using case-insensitive like for weather reasons
    query = FlightData.query.filter(
        (FlightData.delay_minutes > 0) & 
        (FlightData.delay_reason.ilike('%天气%') | FlightData.delay_reason.ilike('%Weather%') | FlightData.delay_reason.ilike('%雷雨%') | FlightData.delay_reason.ilike('%大雾%'))
    )
    
    # --- Filters ---
    flight_no = request.args.get('flight_no')
    dep_city = request.args.get('dep_city')
    arr_city = request.args.get('arr_city')
    
    if flight_no:
        query = query.filter(FlightData.flight_number.ilike(f"%{flight_no}%"))
    if dep_city:
        query = query.filter(FlightData.departure_city.ilike(f"%{dep_city}%"))
    if arr_city:
        query = query.filter(FlightData.arrival_city.ilike(f"%{arr_city}%"))
        
    pagination = query.order_by(FlightData.scheduled_departure.desc()).paginate(page=request.args.get('page', 1, type=int), per_page=5, error_out=False)
    
    # --- Visualization Data ---
    # 1. Weather Delay Trend (24 Hours)
    now = datetime.datetime.now()
    twenty_four_hours_ago = now - datetime.timedelta(hours=24)
    
    trend_query = db.session.query(
        func.strftime('%H:00', FlightData.scheduled_departure).label('hour'),
        func.avg(FlightData.delay_minutes).label('avg_delay')
    ).filter(
        FlightData.scheduled_departure >= twenty_four_hours_ago,
        (FlightData.delay_reason.ilike('%天气%') | FlightData.delay_reason.ilike('%Weather%'))
    ).group_by('hour').order_by('hour').all()
    
    trend_stats = {
        'hours': [str(r[0]) for r in trend_query if r[0]],
        'chart_values': [round(float(r[1] or 0), 1) for r in trend_query if r[0]]
    }
    
    if not trend_stats['hours']:
        trend_stats = {'hours': ['00:00', '06:00', '12:00', '18:00'], 'chart_values': [0, 0, 0, 0]}

    # 2. Weather Specificity (Bar Chart)
    city_weather_query = db.session.query(
        FlightData.departure_city,
        func.count(FlightData.id).label('count')
    ).filter(
        (FlightData.delay_reason.ilike('%天气%') | FlightData.delay_reason.ilike('%Weather%'))
    ).group_by(FlightData.departure_city).order_by(func.count(FlightData.id).desc()).limit(5).all()
    
    city_stats = {
        'names': [str(r[0]) for r in city_weather_query if r[0]],
        'chart_values': [int(r[1]) for r in city_weather_query if r[0]]
    }

    all_dep_cities = db.session.query(FlightData.departure_city).distinct().all()
    dep_cities = sorted([c[0] for c in all_dep_cities if c[0]])
    all_arr_cities = db.session.query(FlightData.arrival_city).distinct().all()
    arr_cities = sorted([c[0] for c in all_arr_cities if c[0]])

    return render_template('weather_delays.html', 
        flights=pagination.items, 
        pagination=pagination,
        trend_stats=trend_stats,
        city_stats=city_stats,
        dep_cities=dep_cities,
        arr_cities=arr_cities
    )

@bp.route('/predict', methods=['GET', 'POST'])
@login_required
def predict():
    from app.models import FlightData
    from app import db
    
    if request.method == 'POST':
        from app.services.local_llm_service import analyze_flight_delay
        
        data = request.json
        flight_data = {
            'flight_no': data.get('flight_no'),
            'dep_city': data.get('dep_city'),
            'arr_city': data.get('arr_city'),
            'planned_time': data.get('planned_time')
        }
        # In a real scenario, weather data would be fetched here using the arr_city
        weather_data = {
            'description': 'Thunderstorms',
            'precipitation': 15.5,
            'wind_speed': 12.0
        }
        
        prediction = analyze_flight_delay(flight_data, weather_data)
        return jsonify(prediction)
    
    # --- Dynamic Dropdown Data ---
    all_dep_cities = db.session.query(FlightData.departure_city).distinct().all()
    dep_cities = sorted([c[0] for c in all_dep_cities if c[0]])
    
    all_arr_cities = db.session.query(FlightData.arrival_city).distinct().all()
    arr_cities = sorted([c[0] for c in all_arr_cities if c[0]])
    
    all_flights = db.session.query(FlightData.flight_number).distinct().all()
    flight_nos = sorted([f[0] for f in all_flights if f[0]])
        
    return render_template('predict.html', 
        dep_cities=dep_cities, 
        arr_cities=arr_cities, 
        flight_nos=flight_nos
    )

@bp.route('/etl')
@login_required
def etl():
    if current_user.role != 'admin':
        abort(403)
    return render_template('etl.html')

@bp.route('/admin')
@login_required
def admin():
    if current_user.role != 'admin':
        abort(403)
    return render_template('admin.html')

@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'update_profile':
            current_user.username = request.form.get('username')
            current_user.email = request.form.get('email')
            db.session.commit()
            flash('个人资料已更新', 'success')
        elif action == 'change_password':
            old_pass = request.form.get('old_password')
            new_pass = request.form.get('new_password')
            if current_user.check_password(old_pass):
                current_user.set_password(new_pass)
                db.session.commit()
                flash('密码已修改', 'success')
            else:
                flash('旧密码错误', 'danger')
        return redirect(url_for('main.profile'))
    return render_template('profile.html')

@bp.route('/data_quality')
@login_required
def data_quality():
    from app.models import FlightData
    from sqlalchemy import func
    
    total_count = FlightData.query.count()
    missing_dep = FlightData.query.filter(FlightData.departure_city == None).count()
    missing_arr = FlightData.query.filter(FlightData.arrival_city == None).count()
    missing_reason = FlightData.query.filter((FlightData.delay_minutes > 15) & (FlightData.delay_reason == None)).count()
    
    quality_score = 100
    if total_count > 0:
        penalty = (missing_dep + missing_arr + missing_reason) / (total_count * 3) * 100
        quality_score = max(0, 100 - int(penalty))
        
    stats = {
        'total': total_count,
        'missing_dep': missing_dep,
        'missing_arr': missing_arr,
        'missing_reason': missing_reason,
        'quality_score': quality_score
    }
    return render_template('data_quality.html', stats=stats)

@bp.route('/notifications')
@login_required
def notifications():
    from app.models import Announcement
    announcements = Announcement.query.filter_by(is_active=True).order_by(Announcement.created_at.desc()).all()
    return render_template('notifications.html', announcements=announcements)

@bp.route('/api/admin/announcements', methods=['GET', 'POST'])
@login_required
def manage_announcements():
    if current_user.role != 'admin':
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    
    from app.models import Announcement
    if request.method == 'GET':
        anns = Announcement.query.filter_by(is_active=True).order_by(Announcement.created_at.desc()).all()
        return jsonify([{
            'id': a.id,
            'title': a.title,
            'content': a.content,
            'type': a.type,
            'created_at': a.created_at.isoformat()
        } for a in anns])
    
    data = request.json
    new_ann = Announcement(
        title=data.get('title'),
        content=data.get('content'),
        type=data.get('type', 'public'),
        author_id=current_user.id
    )
    db.session.add(new_ann)
    db.session.commit()
    return jsonify({'status': 'success'})

@bp.route('/api/admin/announcements/<int:ann_id>', methods=['DELETE'])
@login_required
def delete_announcement(ann_id):
    if current_user.role != 'admin':
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    from app.models import Announcement
    ann = Announcement.query.get_or_404(ann_id)
    ann.is_active = False # Soft delete
    db.session.commit()
    return jsonify({'status': 'success'})

# --- Admin API Endpoints ---

@bp.route('/api/admin/users', methods=['GET'])
@login_required
def get_users():
    if current_user.role != 'admin':
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    from app.models import User
    users = User.query.all()
    user_list = [{
        'id': u.id,
        'username': u.username,
        'email': u.email,
        'role': u.role,
        'last_active': '2026-02-25 15:30' # Placeholder, would need an activity tracking mixin
    } for u in users]
    return jsonify(user_list)

@bp.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
@login_required
def delete_user(user_id):
    if current_user.role != 'admin':
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    if current_user.id == user_id:
        return jsonify({'status': 'error', 'message': '不能删除当前登录账号'}), 400
    from app.models import User
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'status': 'success'})

@bp.route('/api/admin/users/<int:user_id>/role', methods=['PATCH'])
@login_required
def update_user_role(user_id):
    if current_user.role != 'admin':
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    from app.models import User
    user = User.query.get_or_404(user_id)
    new_role = request.json.get('role')
    if new_role not in ['user', 'admin']:
        return jsonify({'status': 'error', 'message': 'Invalid role'}), 400
    user.role = new_role
    db.session.commit()
    return jsonify({'status': 'success'})

@bp.route('/api/admin/data/clear', methods=['POST'])
@login_required
def clear_data():
    if current_user.role != 'admin':
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    data_type = request.json.get('type') # 'flight' or 'weather'
    try:
        if data_type == 'flight':
            db.session.query(FlightData).delete()
        elif data_type == 'weather':
            from app.models import WeatherData
            db.session.query(WeatherData).delete()
        db.session.commit()
        return jsonify({'status': 'success'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@bp.route('/api/admin/config', methods=['GET', 'POST'])
@login_required
def manage_config():
    if current_user.role != 'admin':
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 403
    if request.method == 'POST':
        # In a real app, this would update env vars or a config file
        # For demo, we just return success
        return jsonify({'status': 'success', 'message': '配置已模拟更新'})
    
    from config import Config
    return jsonify({
        'AVIATION_STACK_KEY': 'N/A', # Not present in config.py
        'SENIVERSE_KEY': '******' + Config.SENIVERSE_API_KEY[-4:] if hasattr(Config, 'SENIVERSE_API_KEY') else 'N/A',
        'SQLALCHEMY_DATABASE_URI': Config.SQLALCHEMY_DATABASE_URI
    })
