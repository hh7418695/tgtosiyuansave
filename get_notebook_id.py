#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
获取思源笔记的笔记本 ID
"""
import requests
import config

def get_notebooks():
    """获取所有笔记本列表"""
    url = f"{config.SIYUAN_API_URL}/api/notebook/lsNotebooks"
    headers = {
        'Authorization': f'Token {config.SIYUAN_API_TOKEN}',
        'Content-Type': 'application/json'
    }

    try:
        response = requests.post(url, headers=headers, json={}, timeout=30)
        response.raise_for_status()
        result = response.json()

        if result.get('code') == 0:
            notebooks = result.get('data', {}).get('notebooks', [])

            print("\n" + "="*60)
            print("思源笔记本列表：")
            print("="*60)

            if not notebooks:
                print("未找到任何笔记本！")
            else:
                for notebook in notebooks:
                    print(f"\n笔记本名称: {notebook.get('name')}")
                    print(f"笔记本 ID:  {notebook.get('id')}")
                    print(f"是否关闭:   {'是' if notebook.get('closed') else '否'}")
                    print("-" * 60)

                print("\n请将上面的笔记本 ID 复制到 config.py 的 NOTEBOOK_ID 配置中")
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
