import sys
import os
import time

try:
    from app import create_app, db
    from generate_mock_delays import generate_mock_delays
except ImportError as e:
    print(f"❌ 导入错误: {e}")
    print("请确保已激活虚拟环境，并且安装了所有相关的依赖 (pip install -r requirements.txt)。")
    sys.exit(1)

def run():
    print("=" * 60)
    print("🚀 航班数据延误大屏分析系统 - 快速一键启动控制台")
    print("=" * 60)
    
    # 步骤 1：生成模拟航班数据
    print("\n[1/3] 正在对当前数据库重置并生成模拟延误航班测试数据...")
    try:
        generate_mock_delays()
        time.sleep(1)
    except Exception as e:
        print(f"❌ 模拟数据生成阶段失败：{e}")
        sys.exit(1)
        
    print("\n[2/3] 数据准备完毕。系统初始化完成。")
    print("\n[3/3] 正在挂载 Gunicorn / Waitress / Flask 开发服务器...")
    print("👉 服务器将在 http://127.0.0.1:5000 运行")
    print("👉 请在浏览器中打开上方地址查看最终的前端呈现展示\n")
    print("=" * 60)
    
    # 步骤 2：启动应用
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)

if __name__ == '__main__':
    run()
