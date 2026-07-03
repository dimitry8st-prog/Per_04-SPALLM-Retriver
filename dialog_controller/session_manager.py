"""
Менеджер сессий пользователей.
Управляет состоянием диалогов и контекстом пользователей.
"""

from typing import Dict, Optional, TYPE_CHECKING
from datetime import datetime, timedelta
import logging

from .user_context import UserContext

if TYPE_CHECKING:
    from storage.user_db import UserDatabase

logger = logging.getLogger(__name__)


class SessionManager:
    """Менеджер сессий пользователей."""
    
    def __init__(
        self,
        session_timeout: int = 3600,
        user_db: "UserDatabase" = None,
        max_history_messages: int = 20,
    ):
        """
        Инициализирует менеджер сессий.
        
        Args:
            session_timeout: Таймаут сессии в секундах (по умолчанию 1 час)
            user_db: БД пользователей для сохранения истории диалога
            max_history_messages: Максимум сообщений в сохранённой истории
        """
        self.sessions: Dict[str, UserContext] = {}
        self.session_timeout = session_timeout
        self.user_db = user_db
        self.max_history_messages = max_history_messages
        
        logger.info(f"SessionManager инициализирован (timeout={session_timeout}s)")
    
    def _load_history(self, session: UserContext):
        """Загружает историю диалога из постоянного хранилища."""
        if not self.user_db:
            return
        for msg in self.user_db.get_conversation_history(session.user_id):
            session.conversation_history.append({
                "role": msg["role"],
                "content": msg["content"],
                "timestamp": msg.get("timestamp", datetime.now().isoformat()),
            })
        session.message_count = len(session.conversation_history)

    def _persist_history(self, session: UserContext):
        """Сохраняет историю диалога в постоянное хранилище."""
        if not self.user_db:
            return
        history = session.get_conversation_history(
            max_messages=self.max_history_messages,
            include_timestamps=True,
        )
        self.user_db.set_conversation_history(session.user_id, history)

    def add_message(self, user_id: str, role: str, content: str) -> UserContext:
        """Добавляет сообщение в сессию и сохраняет историю."""
        session = self.get_or_create_session(user_id)
        session.add_message(role, content)
        self._persist_history(session)
        return session

    def clear_conversation_history(self, user_id: str) -> UserContext:
        """Очищает историю диалога в памяти и в хранилище."""
        session = self.get_or_create_session(user_id)
        session.clear_conversation_history()
        if self.user_db:
            self.user_db.clear_conversation_history(str(user_id))
        return session

    def get_or_create_session(self, user_id: str) -> UserContext:
        """
        Получает существующую сессию или создает новую.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Контекст пользователя
        """
        user_id = str(user_id)
        
        # Проверяем существующую сессию
        if user_id in self.sessions:
            session = self.sessions[user_id]
            
            # Проверяем, не истекла ли сессия
            if not session.is_expired(self.session_timeout):
                session.update_last_activity()
                return session
            else:
                logger.info(f"Сессия пользователя {user_id} истекла, пересоздаём")
                del self.sessions[user_id]
        
        session = UserContext(user_id)
        self._load_history(session)
        self.sessions[user_id] = session
        
        logger.info(
            f"Создана сессия для {user_id} "
            f"(история: {len(session.conversation_history)} сообщений)"
        )
        
        return session
    
    def get_session(self, user_id: str) -> Optional[UserContext]:
        """
        Получает существующую сессию без создания новой.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Контекст пользователя или None
        """
        user_id = str(user_id)
        return self.sessions.get(user_id)
    
    def delete_session(self, user_id: str):
        """
        Удаляет сессию пользователя.
        
        Args:
            user_id: ID пользователя
        """
        user_id = str(user_id)
        if user_id in self.sessions:
            del self.sessions[user_id]
            logger.info(f"Сессия пользователя {user_id} удалена")
    
    def cleanup_expired_sessions(self):
        """Удаляет истекшие сессии."""
        expired = []
        
        for user_id, session in self.sessions.items():
            if session.is_expired(self.session_timeout):
                expired.append(user_id)
        
        for user_id in expired:
            del self.sessions[user_id]
            logger.info(f"Удалена истекшая сессия: {user_id}")
        
        if expired:
            logger.info(f"Очищено {len(expired)} истекших сессий")
    
    def get_active_session_count(self) -> int:
        """
        Получает количество активных сессий.
        
        Returns:
            Количество активных сессий
        """
        # Сначала очищаем истекшие
        self.cleanup_expired_sessions()
        return len(self.sessions)
    
    def get_all_user_ids(self) -> list:
        """
        Получает список всех активных пользователей.
        
        Returns:
            Список ID пользователей
        """
        self.cleanup_expired_sessions()
        return list(self.sessions.keys())

