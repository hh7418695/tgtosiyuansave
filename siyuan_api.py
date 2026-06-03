import requests
import os
from datetime import datetime
from typing import Optional, List


class SiYuanAPI:
    """思源笔记 API 封装类"""

    def __init__(self, api_url: str, api_token: str, notebook_id: str):
        """
        初始化思源笔记 API

        Args:
            api_url: 思源笔记 API 地址，例如 http://127.0.0.1:6806
            api_token: API Token
            notebook_id: 笔记本 ID
        """
        self.api_url = api_url.rstrip('/')
        self.api_token = api_token
        self.notebook_id = notebook_id
        self.headers = {
            'Authorization': f'Token {api_token}',
            'Content-Type': 'application/json'
        }

    def _request(self, endpoint: str, data: dict, timeout: int = 30) -> Optional[dict]:
        """
        发送请求到思源笔记 API

        Args:
            endpoint: API 端点
            data: 请求数据
            timeout: 请求超时秒数

        Returns:
            响应数据，失败返回 None
        """
        url = f"{self.api_url}{endpoint}"
        try:
            response = requests.post(url, json=data, headers=self.headers, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            return None

    def upload_image(self, image_path: str) -> Optional[str]:
        """
        上传图片到思源笔记

        Args:
            image_path: 图片文件路径

        Returns:
            图片在思源笔记中的路径，失败返回 None
        """
        if not os.path.exists(image_path):
            return None

        try:
            with open(image_path, 'rb') as f:
                files = {
                    'file[]': (os.path.basename(image_path), f, 'image/jpeg')
                }

                headers = {
                    'Authorization': f'Token {self.api_token}'
                }

                url = f"{self.api_url}/api/asset/upload"
                response = requests.post(url, files=files, headers=headers,
                                         data={'assetsDirPath': '/assets/'}, timeout=60)
                response.raise_for_status()
                result = response.json()

                if result.get('code') == 0:
                    succ_map = result.get('data', {}).get('succMap', {})
                    return succ_map.get(os.path.basename(image_path))

                return None
        except (requests.RequestException, OSError):
            return None

    def create_message_document(self, doc_path_prefix: str, title: str, text: str,
                                image_paths: List[str] = None) -> bool:
        """
        以消息为内容新建一个独立文档

        Args:
            doc_path_prefix: 文档存放的文件夹路径，例如 /Telegram消息
            title: 消息标题（作为文档名和 H1）
            text: 文本内容
            image_paths: 图片文件路径列表

        Returns:
            是否成功
        """
        # 先上传所有图片，收集思源资源路径
        siyuan_image_paths = []
        if image_paths:
            for p in image_paths:
                uploaded = self.upload_image(p)
                if uploaded:
                    siyuan_image_paths.append(uploaded)
                else:
                    siyuan_image_paths.append(f"*[图片上传失败: {os.path.basename(p)}]*")

        # 构建文档 Markdown
        markdown = f"# {title}\n\n"
        if text:
            markdown += f"{text}\n\n"
        for ip in siyuan_image_paths:
            if ip.startswith("*["):
                markdown += f"{ip}\n\n"
            else:
                markdown += f"![image]({ip})\n\n"

        # 文档名：日期_时间_安全标题（去除文件系统敏感字符，加时间防重名）
        safe_title = title.strip() or "无标题"
        for ch in '/\\:*?"<>|':
            safe_title = safe_title.replace(ch, '-')
        safe_title = safe_title[:50]
        time_prefix = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        doc_path = f"{doc_path_prefix}/{time_prefix}_{safe_title}"

        result = self._request('/api/filetree/createDocWithMd', {
            'notebook': self.notebook_id,
            'path': doc_path,
            'markdown': markdown
        })

        return result is not None and result.get('code') == 0
