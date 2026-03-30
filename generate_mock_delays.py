import random
from datetime import datetime, timedelta
from app import create_app, db
from app.models import FlightData

app = create_app()

def generate_mock_delays():
    with app.app_context():
        # Clean current flight data to avoid overlap or just append. Let's append to existing if any, 
        # but to have a clean presentation we can wipe old flights if needed. Let's just wipe and rebuild.
        db.session.query(FlightData).delete()
        
        cities = ['北京', '上海', '广州', '深圳', '成都', '昆明', '杭州', '西安']
        airlines = ['中国国航', '东方航空', '南方航空', '海南航空', '四川航空', '厦门航空', '吉祥航空']
        reasons_weather = ['雷雨天气', '突发暴雨', '大雾低能见度', '强对流天气', '强侧风', '除冰雪作业']
        reasons_other = ['航空管制', '流量控制', '飞机调配晚到', '机械故障排查', '旅客原因']
        
        mock_flights = []
        now = datetime.now()
        
        # Generate 150 flights total: 100 delays, 50 on-time
        for i in range(150):
            dep_city = random.choice(cities)
            arr_city = random.choice([c for c in cities if c != dep_city])
            airline = random.choice(airlines)
            flight_num = f"{airline[0]}{airline[1]}{random.randint(1000, 9999)}"
            
            # Scheduled time: -12h to +12h from now
            offset = random.randint(-720, 720)
            scheduled_dep = now + timedelta(minutes=offset)
            distance = random.randint(800, 2500)
            flight_time = timedelta(minutes=distance // 12)
            scheduled_arr = scheduled_dep + flight_time
            
            is_delayed = i < 100
            
            if is_delayed:
                status = random.choice(['延误', '严重延误', '严重延误', '取消'])
                if status == '取消':
                    delay_min = 0
                    actual_dep = None
                    actual_arr = None
                else:
                    delay_min = random.choice([
                        random.randint(15, 45),  # 30% kind of light delay
                        random.randint(45, 120), # 50% medium
                        random.randint(120, 300) # 20% heavy
                    ])
                    actual_dep = scheduled_dep + timedelta(minutes=delay_min)
                    actual_arr = scheduled_arr + timedelta(minutes=delay_min)
                
                # 70% weather reasons, 30% others
                if random.random() < 0.7:
                    reason = random.choice(reasons_weather)
                else:
                    reason = random.choice(reasons_other)
            else:
                status = '准点'
                delay_min = random.randint(0, 10)
                actual_dep = scheduled_dep + timedelta(minutes=delay_min)
                actual_arr = scheduled_arr + timedelta(minutes=delay_min)
                reason = '-'
                
            flight = FlightData(
                flight_number=flight_num,
                airline=airline,
                departure_city=dep_city,
                arrival_city=arr_city,
                aircraft_type=random.choice(['B737', 'A320', 'A350', 'B787', 'A330']),
                distance=distance,
                scheduled_departure=scheduled_dep,
                actual_departure=actual_dep,
                scheduled_arrival=scheduled_arr,
                actual_arrival=actual_arr,
                status=status,
                delay_minutes=delay_min,
                delay_reason=reason,
                price=random.randint(500, 2500)
            )
            mock_flights.append(flight)
            
        db.session.add_all(mock_flights)
        db.session.commit()
        print(f"✅ 成功生成并注入 {len(mock_flights)} 条模拟测试航班数据（其中包含大量气象延误）。")

if __name__ == "__main__":
    generate_mock_delays()
