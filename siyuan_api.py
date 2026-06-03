import requests
import os
from datetime import datetime
from typing import Optional, List


class SiYuanAPI:
    """思源笔记 API 封装类"""

    def __init__(self, api_url: str, api_token: str):
        """
        初始化思源笔记 API

        Args:
            api_url: 思源笔记 API 地址，例如 http://127.0.0.1:6806
            api_token: API Token
        """
        self.api_url = api_url.rstrip('/')
        self.api_token = api_token
        self.headers = {
            'Authorization': f'Token {api_token}',
            'Content-Type': 'application/json'
        }
        # 缓存文档信息，避免每次重复 SQL 查询
        self._doc_cache: dict = {}

    def _request(self, endpoint: str, data: dict, timeout: int = 30) -> Optional[dict]:
        """发送请求到思源笔记 API，失败返回 None"""
        url = f"{self.api_url}{endpoint}"
        try:
            response = requests.post(url, json=data, headers=self.headers, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            return None

    def _get_document_info(self, doc_id: str) -> Optional[dict]:
        """查询文档信息（box 和 hpath），带缓存"""
        if doc_id in self._doc_cache:
            return self._doc_cache[doc_id]
        sql = f"SELECT * FROM blocks WHERE id = '{doc_id}' AND type = 'd' LIMIT 1"
        result = self._request('/api/query/sql', {'stmt': sql})
        if result and result.get('code') == 0 and result.get('data'):
            info = result['data'][0]
            self._doc_cache[doc_id] = info
            return info
        return None

    def upload_image(self, image_path: str) -> Optional[str]:
        """上传图片到思源笔记，返回资源路径，失败返回 None"""
        if not os.path.exists(image_path):
            return None

        try:
            with open(image_path, 'rb') as f:
                files = {'file[]': (os.path.basename(image_path), f, 'image/jpeg')}
                headers = {'Authorization': f'Token {self.api_token}'}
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

    def create_message_document(self, parent_doc_id: str, title: str, text: str,
                                image_paths: List[str] = None) -> bool:
        """
        在指定父文档下新建一个子文档

        Args:
            parent_doc_id: 父文档 ID（消息将在此文档下创建子文档）
            title: 文档标题（作为文档名和 H1）
            text: 文本内容
            image_paths: 图片文件路径列表

        Returns:
            是否成功
        """
        # 查询父文档信息（获取所属 notebook 和路径）
        parent = self._get_document_info(parent_doc_id)
        if parent is None:
            return False

        box = parent.get('box', '')
        hpath = parent.get('hpath', '')

        # 上传图片
        siyuan_image_paths = []
        if image_paths:
            for p in image_paths:
                uploaded = self.upload_image(p)
                if uploaded:
                    siyuan_image_paths.append(uploaded)
                else:
                    siyuan_image_paths.append(f"*[图片上传失败: {os.path.basename(p)}]*")

        # 构建 Markdown
        markdown = f"# {title}\n\n"
        if text:
            markdown += f"{text}\n\n"
        for ip in siyuan_image_paths:
            if ip.startswith("*["):
                markdown += f"{ip}\n\n"
            else:
                markdown += f"![image]({ip})\n\n"

        # 文档名：日期_时间_安全标题
        safe_title = title.strip() or "无标题"
        for ch in '/\\:*?"<>|':
            safe_title = safe_title.replace(ch, '-')
        safe_title = safe_title[:50]
        time_prefix = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        doc_path = f"{hpath}/{time_prefix}_{safe_title}"

        result = self._request('/api/filetree/createDocWithMd', {
            'notebook': box,
            'path': doc_path,
            'markdown': markdown
        })

        return result is not None and result.get('code') == 0
