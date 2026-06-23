"""应用配置模块 — 基于 pydantic-settings 的环境变量管理。"""

from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    """全局配置单例，从 backend/.env 文件读取环境变量。

    所有配置项通过 settings.<name> 访问，计算属性提供常用目录路径。
    """

    # ── 应用基础配置 ──
    app_env: str = "local"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # ── 千问 (Qwen) 嵌入模型配置（DashScope）──
    qwen_api_key: str = ""
    qwen_embedding_model: str = ""
    qwen_rank_model: str = "qwen3-vl-rerank"

    # ── Chat 模型配置（DeepSeek / OpenAI 兼容接口）──
    api_key: str = ""
    base_url: str = ""
    model: str = ""

    # ── 向量数据库 & Mock 数据路径 ──
    chroma_persist_dir: str = "storage/chroma"
    mock_data_dir: str = "mock"
    sse_heartbeat_seconds: int = 15

    # pydantic-settings: 使用绝对路径加载 .env，避免工作目录不同导致加载失败
    model_config = {
        "env_file": str(Path(__file__).resolve().parent.parent.parent / ".env"),
        "env_file_encoding": "utf-8",
    }

    @property
    def base_dir(self) -> Path:
        """项目根目录 (backend/)。"""
        return Path(__file__).resolve().parent.parent.parent

    @property
    def mock_dir(self) -> Path:
        """Mock JSON 数据目录 (backend/mock/)。"""
        return self.base_dir / self.mock_data_dir

    @property
    def chroma_dir(self) -> Path:
        """Chroma 向量持久化目录。"""
        return self.base_dir / self.chroma_persist_dir


# 全局配置单例
settings = Settings()
