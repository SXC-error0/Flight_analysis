import requests
import json
import logging
import os

logger = logging.getLogger(__name__)

# This module integrates a local LLM compatible API (e.g. from vLLM/Ollama proxy)
# based on user config endpoint: http://127.0.0.1:8045

LOCAL_LLM_BASE_URL = os.environ.get("LOCAL_LLM_BASE_URL", "http://127.0.0.1:8045/v1")
LOCAL_LLM_API_KEY = os.environ.get("LOCAL_LLM_API_KEY", "sk-bc6b8541eff6427a99184eb679264313")
LOCAL_LLM_MODEL = os.environ.get("LOCAL_LLM_MODEL", "qwen2.5-coder-7b-instruct") # Can be any local model

def analyze_flight_delay(flight_data, weather_data):
    """
    Sends flight and weather context to the local LLM and asks for a prediction.
    """
    
    prompt = f"""You are an expert AI system for predicting flight delays based on weather and operational factors.
Given the following details, please provide a short, professional analysis and a predicted delay probability (0% to 100%).
IMPORTANT: You MUST answer entirely in Simplified Chinese (简体中文).

Flight Details:
- Number: {flight_data.get('flight_no', 'Unknown')}
- Departure: {flight_data.get('dep_city', 'Unknown')}
- Arrival: {flight_data.get('arr_city', 'Unknown')}
- Planned Time: {flight_data.get('planned_time', 'Unknown')}

Weather Details at Destination:
- Description: {weather_data.get('description', 'Unknown')}
- Precipitation: {weather_data.get('precipitation', '0')} mm
- Wind Speed: {weather_data.get('wind_speed', '0')} m/s

Please provide your response in the following JSON format strictly:
{{
  "probability_percentage": 50,
  "delay_range_minutes": "30-60",
  "analysis_summary": "请用一两句话简短总结延误的主要原因...",
  "key_factors": [
    {{"factor": "雷暴天气等因素名称", "impact_percentage": 60}},
    {{"factor": "航空管制等因素名称", "impact_percentage": 40}}
  ]
}}"""

    headers = {
        "Authorization": f"Bearer {LOCAL_LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "model": LOCAL_LLM_MODEL,
        "max_tokens": 1024,
        "temperature": 0.2, # Low temperature for more deterministic JSON output
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }
    
    try:
        url = LOCAL_LLM_BASE_URL.rstrip('/') + '/chat/completions'
        
        response = requests.post(url, headers=headers, json=payload, timeout=20)
        response.raise_for_status()
        response_data = response.json()
        
        text = response_data['choices'][0]['message']['content']
        # Clean markdown wrappers if any
        text = text.replace('```json', '').replace('```', '')
        return json.loads(text)
        
    except Exception as e:
        logger.warning(f"Error calling Local LLM API: {e}, using simulated response for demonstration.")
        # Fallback simulated response
        simulated_response = {
            "probability_percentage": 82,
            "delay_range_minutes": "60 - 90",
            "analysis_summary": "模型综合评判(本地API连接失败的模拟数据)：受强对流降雪天气及前序航班晚点双重影响，本次航班发生延误的概率极大。",
            "key_factors": [
                {"factor": "目标机场雷暴预警", "impact_percentage": 65},
                {"factor": "前序航班已晚点", "impact_percentage": 25},
                {"factor": "时段流量控制", "impact_percentage": 10}
            ]
        }
        return simulated_response
