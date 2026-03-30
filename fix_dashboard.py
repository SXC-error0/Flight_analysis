import os

content = r'''{% extends 'base.html' %}

{% block content %}
<div class="row g-4 mb-4">
    <!-- KPI Cards -->
    <div class="col-md-3">
        <div class="glass-panel stat-card">
            <p>今日累计进出港航班</p>
            <h3 id="kpi-total">{{ stats.total_flights }}</h3>
        </div>
    </div>
    <div class="col-md-3">
        <div class="glass-panel stat-card">
            <p>当前受阻/延误航班</p>
            <h3 id="kpi-delayed" style="color: #ff7b72;">{{ stats.delayed_flights }}</h3>
        </div>
    </div>
    <div class="col-md-3">
        <div class="glass-panel stat-card">
            <p>整体延误率</p>
            <h3 id="kpi-rate" style="color: #ffa657;">{{ stats.delay_rate }}</h3>
        </div>
    </div>
    <div class="col-md-3">
        <div class="glass-panel stat-card text-primary">
            <p>平均延误时长</p>
            <h3 id="kpi-avg" style="color: #6c5ce7;">{{ stats.avg_delay_min }} min</h3>
        </div>
    </div>
</div>

<div class="row g-4 mb-4">
    <!-- 3D Flight Flow Map -->
    <div class="col-md-8">
        <div class="glass-panel">
            <h5 class="mb-3" style="color:#58a6ff; font-weight:600;"><i class="bi bi-globe-asia-australia"></i>
                全国航班骨干流向3D全景态势地图</h5>
            <div id="flight-map-3d" style="width: 100%; height: 500px;"></div>
        </div>
    </div>
    <!-- Delay Warning Wall -->
    <div class="col-md-4">
        <div class="glass-panel" style="height: 100%;">
            <h5 class="mb-3" style="color:#ff7b72; font-weight:600;"><i class="bi bi-fire"></i> 实时突发延误播报排队墙</h5>
            <div class="list-group list-group-flush" style="max-height: 450px; overflow-y: auto;" id="delay-wall">
                {% for flight in delay_wall %}
                <div class="list-group-item bg-transparent text-light border-secondary">
                    <div class="d-flex w-100 justify-content-between">
                        <h6 class="mb-1 fw-bold text-danger">{{ flight.flight_no }}</h6>
                        <small>{{ flight.time_ago }}</small>
                    </div>
                    <p class="mb-1 text-secondary">{{ flight.dep }} <i class="bi bi-arrow-right small"></i> {{ flight.arr }}</p>
                    <small style="color: #ffa657;">{{ flight.reason }}，预计延误 {{ flight.delay_min }} 分钟</small>
                </div>
                {% else %}
                <div class="list-group-item bg-transparent text-secondary text-center border-0 mt-4">
                    当前暂无严重延误航班记录
                </div>
                {% endfor %}
            </div>
        </div>
    </div>
</div>

<div class="row g-4">
    <!-- Weather Radar -->
    <div class="col-md-6">
        <div class="glass-panel" style="height: 100%;">
            <h5 class="mb-3" style="color:#00f2fe; font-weight:600;"><i class="bi bi-radar"></i> 各大枢纽场面气象要素雷达监测</h5>
            <div class="d-flex flex-wrap flex-md-nowrap align-items-center">
                <div id="weather-radar-chart" style="width: 100%; height: 350px; flex: 1.5;"></div>
                <div id="weather-details-list" class="ms-3"
                    style="flex: 1; min-width: 150px; border-left: 1px solid rgba(255,255,255,0.1); padding-left: 15px;">
                    {% for detail in radar_details %}
                    <div class="mb-3 weather-item">
                        <div class="d-flex align-items-center mb-1">
                            <i class="bi {{ detail.icon }} me-2 text-info"></i>
                            <span class="fw-bold">{{ detail.city }}</span>
                            <span class="ms-auto badge bg-dark-subtle text-info">{{ detail.condition }}</span>
                        </div>
                        <div class="small text-secondary d-flex justify-content-between">
                            <span>温度: {{ detail.temp }}</span>
                            <span>风速: {{ detail.wind }}</span>
                            <span>能见度: {{ detail.vis }}</span>
                        </div>
                    </div>
                    {% endfor %}
                </div>
            </div>
        </div>
    </div>
    <div class="col-md-6">
        <div class="glass-panel">
            <h5 class="chart-title"><i class="bi bi-pie-chart text-secondary"></i> 今日全局延误归因分布状况</h5>
            <div id="delay-cause-chart" style="width: 100%; height: 350px;"></div>
        </div>
    </div>
</div>
{% endblock %}

{% block scripts %}
<script>
    // Inject server-side data safely into JS variables
    const MAP_COORDS = {{ map_coords | tojson }};
    const CITY_COORDS = {{ city_coords | tojson }};
    const RADAR_CITIES = {{ radar_cities | tojson }};
    const RADAR_STATS = {{ radar_stats | tojson }};
    const REASON_STATS = {{ reason_stats | tojson }};

    // Global chart instances
    let flightMap, weatherRadar, delayCausePie;

    const initFlightMap = () => {
        flightMap = echarts.init(document.getElementById('flight-map-3d'));
        flightMap.setOption({
            backgroundColor: 'transparent',
            globe: {
                baseTexture: 'https://cdn.jsdelivr.net/gh/apache/echarts-website@asf-site/examples/data-gl/asset/world.topo.bathy.200401.jpg',
                heightTexture: 'https://cdn.jsdelivr.net/gh/apache/echarts-website@asf-site/examples/data-gl/asset/bathymetry_bw_composite_4k.jpg',
                shading: 'lambert',
                light: {
                    ambient: { intensity: 0.4 },
                    main: { intensity: 1.5 }
                },
                viewControl: {
                    autoRotate: true,
                    targetCoord: [104.195397, 35.86166],
                    zoomSensitivity: 1,
                    distance: 70
                }
            },
            series: [{
                type: 'lines3D',
                coordinateSystem: 'globe',
                effect: {
                    show: true,
                    trailWidth: 2,
                    trailOpacity: 1,
                    trailLength: 0.2,
                    constantSpeed: 5
                },
                blendMode: 'lighter',
                lineStyle: { width: 1, color: '#00f2fe', opacity: 0.5 },
                data: MAP_COORDS
            }, {
                type: 'scatter3D',
                coordinateSystem: 'globe',
                blendMode: 'lighter',
                symbolSize: 5,
                itemStyle: { color: '#ff9f43', opacity: 1 },
                label: {
                    show: true,
                    formatter: '{b}',
                    textStyle: { fontSize: 12, borderOuterWidth: 0, color: '#fff' }
                },
                data: CITY_COORDS
            }]
        });
    };

    const initWeatherRadar = () => {
        weatherRadar = echarts.init(document.getElementById('weather-radar-chart'));
        weatherRadar.setOption({
            backgroundColor: 'transparent',
            radar: {
                indicator: RADAR_CITIES.map(city => ({ name: city, max: 100 })),
                axisName: { color: '#57606f' }
            },
            series: [{
                name: '气象恶劣指数',
                type: 'radar',
                data: [{
                    value: RADAR_STATS,
                    name: '气象恶劣度',
                    areaStyle: { color: 'rgba(9, 132, 227, 0.4)' },
                    lineStyle: { color: '#0984e3' },
                    itemStyle: { color: '#0984e3' }
                }]
            }]
        });
    };

    const initDelayCause = () => {
        delayCausePie = echarts.init(document.getElementById('delay-cause-chart'));
        delayCausePie.setOption({
            backgroundColor: 'transparent',
            tooltip: { trigger: 'item' },
            legend: { top: '5%', left: 'center', textStyle: { color: '#2f3542' } },
            series: [{
                name: '延误原因',
                type: 'pie',
                radius: ['40%', '70%'],
                avoidLabelOverlap: false,
                itemStyle: {
                    borderRadius: 10,
                    borderColor: '#ffffff',
                    borderWidth: 2
                },
                label: { show: false, position: 'center' },
                labelLine: { show: false },
                data: REASON_STATS
            }]
        });
    };

    // Initialize all charts
    initFlightMap();
    initWeatherRadar();
    initDelayCause();

    const refreshDashboardData = async () => {
        try {
            const response = await fetch('/api/dashboard_data');
            const data = await response.json();
            document.getElementById('kpi-total').innerText = data.stats.total_flights;
            document.getElementById('kpi-delayed').innerText = data.stats.delayed_flights;
            document.getElementById('kpi-rate').innerText = data.stats.delay_rate;
            document.getElementById('kpi-avg').innerText = data.stats.avg_delay_min + ' min';

            const wall = document.getElementById('delay-wall');
            if (data.delay_wall.length > 0) {
                wall.innerHTML = data.delay_wall.map(f => `
                    <div class="list-group-item bg-transparent text-light border-secondary">
                        <div class="d-flex w-100 justify-content-between">
                            <h6 class="mb-1 fw-bold text-danger">${f.flight_no}</h6>
                            <small>${f.time_ago}</small>
                        </div>
                        <p class="mb-1 text-secondary">${f.dep} <i class="bi bi-arrow-right small"></i> ${f.arr}</p>
                        <small style="color: #ffa657;">${f.reason}，预计延误 ${f.delay_min} 分钟</small>
                    </div>
                `).join('');
            } else {
                wall.innerHTML = '<div class="list-group-item bg-transparent text-secondary text-center border-0 mt-4">当前暂无严重延误航班记录</div>';
            }

            weatherRadar.setOption({ series: [{ data: [{ value: data.radar_stats }] }] });

            const weatherList = document.getElementById('weather-details-list');
            if (data.radar_details && data.radar_details.length > 0) {
                weatherList.innerHTML = data.radar_details.map(d => `
                    <div class="mb-3 weather-item">
                        <div class="d-flex align-items-center mb-1">
                            <i class="bi ${d.icon} me-2 text-info"></i>
                            <span class="fw-bold">${d.city}</span>
                            <span class="ms-auto badge bg-dark-subtle text-info">${d.condition}</span>
                        </div>
                        <div class="small text-secondary d-flex justify-content-between">
                            <span>温度: ${d.temp}</span>
                            <span>风速: ${d.wind}</span>
                            <span>能见度: ${d.vis}</span>
                        </div>
                    </div>
                `).join('');
            }

            delayCausePie.setOption({ series: [{ data: data.reason_stats }] });
            flightMap.setOption({ series: [{ data: data.map_coords }, { data: data.city_coords }] });
        } catch (error) {
            console.error('Refresh failed:', error);
        }
    };

    setInterval(refreshDashboardData, 30000);

    window.addEventListener('resize', () => {
        flightMap?.resize();
        weatherRadar?.resize();
        delayCausePie?.resize();
    });
</script>
{% endblock %}
'''

with open('app/templates/dashboard.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("Dashboard rewritten successfully.")
