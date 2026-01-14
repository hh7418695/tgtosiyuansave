import requests
import base64
import os
from datetime import datetime
from typing import Optional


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

    def _request(self, endpoint: str, data: dict) -> dict:
        """
        发送请求到思源笔记 API

        Args:
            endpoint: API 端点
            data: 请求数据

        Returns:
            响应数据
        """
        url = f"{self.api_url}{endpoint}"
        response = requests.post(url, json=data, headers=self.headers)
        response.raise_for_status()
        return response.json()

    def get_or_create_document(self, doc_path: str, title: str = None) -> str:
        """
        创建或获取指定路径的文档

        Args:
            doc_path: 文档路径，例如 /telegram保存
            title: 文档标题，如果为None则使用路径最后一部分

        Returns:
            文档 ID
        """
        if title is None:
            title = doc_path.strip('/').split('/')[-1]

        # 尝试通过路径查询文档
        sql = f"SELECT * FROM blocks WHERE type='d' AND hpath LIKE '%{doc_path}%' AND box='{self.notebook_id}' LIMIT 1"
        result = self._request('/api/query/sql', {'stmt': sql})

        if result.get('code') == 0 and result.get('data'):
            return result['data'][0]['id']

        # 如果没有找到，创建新文档
        result = self._request('/api/filetree/createDocWithMd', {
            'notebook': self.notebook_id,
            'path': doc_path,
            'markdown': f"# {title}\n\n"
        })

        if result.get('code') == 0:
            return result['data']
        else:
            raise Exception(f"创建文档失败: {result}")

    def create_daily_note(self) -> str:
        """
        创建或获取今天的日记文档

        Returns:
            文档 ID
        """
        today = datetime.now().strftime("%Y-%m-%d")

        # 尝试通过 SQL 查询今天的日记
        sql = f"SELECT * FROM blocks WHERE type='d' AND content LIKE '%{today}%' AND box='{self.notebook_id}' LIMIT 1"
        result = self._request('/api/query/sql', {'stmt': sql})

        if result.get('code') == 0 and result.get('data'):
            return result['data'][0]['id']

        # 如果没有找到，创建新的日记
        notebook_path = f"/daily/{today}"
        result = self._request('/api/filetree/createDocWithMd', {
            'notebook': self.notebook_id,
            'path': notebook_path,
            'markdown': f"# Telegram 消息 - {today}\n\n"
        })

        if result.get('code') == 0:
            return result['data']
        else:
            raise Exception(f"创建文档失败: {result}")

    def append_text(self, doc_id: str, text: str, time_str: str = None) -> bool:
        """
        在文档末尾追加文本

        Args:
            doc_id: 文档 ID
            text: 要追加的文本
            time_str: 时间戳字符串

        Returns:
            是否成功
        """
        if time_str is None:
            time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        markdown = f"\n## {time_str}\n\n{text}\n\n---\n"

        result = self._request('/api/block/appendBlock', {
            'dataType': 'markdown',
            'data': markdown,
            'parentID': doc_id
        })

        return result.get('code') == 0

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

        with open(image_path, 'rb') as f:
            files = {
                'file[]': (os.path.basename(image_path), f, 'image/jpeg')
            }

            # 注意：上传文件的接口不使用 JSON，需要使用 multipart/form-data
            headers = {
                'Authorization': f'Token {self.api_token}'
            }

            url = f"{self.api_url}/api/asset/upload"
            response = requests.post(url, files=files, headers=headers, data={'assetsDirPath': '/assets/'})
            response.raise_for_status()
            result = response.json()

            if result.get('code') == 0:
                # 返回的数据中包含文件路径
                return result['data']['succMap'][os.path.basename(image_path)]

            return None

    def append_image(self, doc_id: str, image_path: str, caption: str = "", time_str: str = None) -> bool:
        """
        在文档末尾追加图片

        Args:
            doc_id: 文档 ID
            image_path: 图片文件路径
            caption: 图片说明
            time_str: 时间戳字符串

        Returns:
            是否成功
        """
        if time_str is None:
            time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 上传图片
        siyuan_image_path = self.upload_image(image_path)
        if not siyuan_image_path:
            return False

        # 构建 Markdown
        markdown = f"\n## {time_str}\n\n"
        if caption:
            markdown += f"{caption}\n\n"
        markdown += f"![image]({siyuan_image_path})\n\n---\n"

        result = self._request('/api/block/appendBlock', {
            'dataType': 'markdown',
            'data': markdown,
            'parentID': doc_id
        })

        return result.get('code') == 0

    def append_text_with_image(self, doc_id: str, text: str, image_path: str, time_str: str = None) -> bool:
        """
        在文档末尾追加带图片的文本

        Args:
            doc_id: 文档 ID
            text: 文本内容
            image_path: 图片文件路径
            time_str: 时间戳字符串

        Returns:
            是否成功
        """
        if time_str is None:
            time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 上传图片
        siyuan_image_path = self.upload_image(image_path)
        if not siyuan_image_path:
            return False

        # 构建 Markdown
        markdown = f"\n## {time_str}\n\n{text}\n\n![image]({siyuan_image_path})\n\n---\n"

        result = self._request('/api/block/appendBlock', {
            'dataType': 'markdown',
            'data': markdown,
            'parentID': doc_id
        })

        return result.get('code') == 0

    def append_message_block(self, doc_id: str, title: str, text: str,
                            image_paths: list = None, time_str: str = None) -> bool:
        """
        在文档末尾追加一个完整的消息块（带标题、文本、多张图片）

        Args:
            doc_id: 文档 ID
            title: 消息标题
            text: 文本内容
            image_paths: 图片文件路径列表
            time_str: 时间戳字符串

        Returns:
            是否成功
        """
        if time_str is None:
            time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 构建 Markdown
        markdown = f"\n## {title}\n\n"
        markdown += f"**时间:** {time_str}\n\n"

        if text:
            markdown += f"{text}\n\n"

        # 上传并添加所有图片
        if image_paths:
            for image_path in image_paths:
                siyuan_image_path = self.upload_image(image_path)
                if siyuan_image_path:
                    markdown += f"![image]({siyuan_image_path})\n\n"
                else:
                    markdown += f"*[图片上传失败: {os.path.basename(image_path)}]*\n\n"

        markdown += "---\n"

        # 追加到文档
        result = self._request('/api/block/appendBlock', {
            'dataType': 'markdown',
            'data': markdown,
            'parentID': doc_id
        })

        return result.get('code') == 0
