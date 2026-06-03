#!/usr/bin/env python3
"""获取思源笔记的笔记本 ID"""
import os
import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def get_notebooks():
    """获取所有笔记本列表"""
    api_url = os.getenv('SIYUAN_API_URL', 'http://127.0.0.1:6806')
    api_token = os.getenv('SIYUAN_API_TOKEN', '')

    url = f"{api_url}/api/notebook/lsNotebooks"
    headers = {
        'Authorization': f'Token {api_token}',
        'Content-Type': 'application/json'
    }

    try:
        response = requests.post(url, headers=headers, json={}, timeout=30)
        response.raise_for_status()
        result = response.json()

        if result.get('code') == 0:
            notebooks = result.get('data', {}).get('notebooks', [])

            print("\n" + "=" * 60)
            print("思源笔记本列表：")
            print("=" * 60)

            if not notebooks:
                print("未找到任何笔记本！")
            else:
                for notebook in notebooks:
                    print(f"\n笔记本名称: {notebook.get('name')}")
                    print(f"笔记本 ID:  {notebook.get('id')}")
                    print(f"是否关闭:   {'是' if notebook.get('closed') else '否'}")
                    print("-" * 60)

                print("\n请将上面的笔记本 ID 填写到 .env 文件的 NOTEBOOK_ID 中")
                print("建议选择一个未关闭的笔记本\n")
        else:
            print(f"获取笔记本列表失败: {result}")

    except requests.exceptions.RequestException as e:
        print(f"连接失败: {e}")
        print("\n请检查：")
        print("1. 思源笔记是否正在运行")
        print("2. API 地址是否正确（默认：http://127.0.0.1:6806）")
        print("3. API Token 是否正确")


if __name__ == '__main__':
    get_notebooks()
