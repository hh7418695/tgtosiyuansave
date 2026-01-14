import requests
import logging

logger = logging.getLogger(__name__)


class AIApi:
    """AI API 封装类，用于生成标题摘要"""

    def __init__(self, api_url: str, api_key: str, model: str = "gpt-3.5-turbo"):
        """
        初始化 AI API

        Args:
            api_url: AI API 地址
            api_key: API Key
            model: 使用的模型名称
        """
        self.api_url = api_url
        self.api_key = api_key
        self.model = model

    def generate_title(self, content: str, has_images: bool = False) -> str:
        """
        根据内容生成一句话标题

        Args:
            content: 消息内容
            has_images: 是否包含图片

        Returns:
            生成的标题，失败则返回默认标题
        """
        try:
            # 构建提示词
            image_info = "（包含图片）" if has_images else ""
            prompt = f"""请用一句话总结以下内容的主题，要求简洁明了，不超过20个字：

{content[:500]}{image_info}

只返回总结的标题，不要有其他解释。"""

            # 构建请求
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }

            data = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "temperature": 0.7,
                "max_tokens": 100
            }

            # 发送请求
            response = requests.post(self.api_url, json=data, headers=headers, timeout=30)
            response.raise_for_status()
            result = response.json()

            # 提取生成的标题
            if "choices" in result and len(result["choices"]) > 0:
                title = result["choices"][0]["message"]["content"].strip()
                # 移除可能的引号
                title = title.strip('"').strip("'").strip("：").strip(":")
                logger.info(f"AI 生成标题: {title}")
                return title
            else:
                logger.warning("AI API 返回格式异常")
                return self._get_default_title(content, has_images)

        except requests.exceptions.Timeout:
            logger.error("AI API 请求超时")
            return self._get_default_title(content, has_images)
        except requests.exceptions.RequestException as e:
            logger.error(f"AI API 请求失败: {e}")
            return self._get_default_title(content, has_images)
        except Exception as e:
            logger.error(f"生成标题时出错: {e}")
            return self._get_default_title(content, has_images)

    def _get_default_title(self, content: str, has_images: bool) -> str:
        """
        生成默认标题

        Args:
            content: 消息内容
            has_images: 是否包含图片

        Returns:
            默认标题
        """
        # 取前20个字作为标题
        if content:
            title = content[:20].replace('\n', ' ').strip()
            if len(content) > 20:
                title += "..."
        else:
            title = "图片消息" if has_images else "空消息"

        return title
