import re
from typing import Optional


class Validators:
    """Класс для валидации данных"""
    
    @staticmethod
    def validate_nickname(nickname: str) -> tuple[bool, Optional[str]]:
        """
        Валидация псевдонима
        
        Returns:
            (is_valid, error_message)
        """
        if not nickname:
            return False, "Псевдоним не может быть пустым"
        
        # Длина
        if len(nickname) < 3:
            return False, "Псевдоним должен содержать минимум 3 символа"
        
        if len(nickname) > 50:
            return False, "Псевдоним не должен превышать 50 символов"
        
        # Только буквы, цифры, подчёркивание
        if not re.match(r'^[a-zA-Zа-яА-ЯёЁ0-9_]+$', nickname):
            return False, "Псевдоним может содержать только буквы, цифры и подчёркивание"
        
        # Запрещённые слова
        forbidden_words = ['admin', 'administrator', 'moderator', 'bot', 'support']
        if any(word in nickname.lower() for word in forbidden_words):
            return False, "Этот псевдоним зарезервирован"
        
        return True, None
    
    @staticmethod
    def validate_post_content(content: str, allow_empty: bool = False) -> tuple[bool, Optional[str]]:
        """
        Валидация содержимого поста
        
        Returns:
            (is_valid, error_message)
        """
        if (not content or not content.strip()) and not allow_empty:
            return False, "Пост не может быть пустым"
        
        if len(content) > 4000:
            return False, "Пост слишком длинный (максимум 4000 символов)"
        
        return True, None
    
    @staticmethod
    def validate_message_content(content: str) -> tuple[bool, Optional[str]]:
        """
        Валидация содержимого сообщения
        
        Returns:
            (is_valid, error_message)
        """
        if not content or not content.strip():
            return False, "Сообщение не может быть пустым"
        
        if len(content) > 4000:
            return False, "Сообщение слишком длинное (максимум 4000 символов)"
        
        return True, None


class ContentFilter:
    """Класс для фильтрации контента"""
    
    @staticmethod
    def contains_urls(text: str) -> bool:
        """Проверка на наличие URL"""
        url_pattern = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
        return bool(re.search(url_pattern, text))
    
    @staticmethod
    def contains_telegram_links(text: str) -> bool:
        """Проверка на Telegram-ссылки"""
        telegram_patterns = [
            r't\.me/',
            r'@[a-zA-Z0-9_]{5,}',
            r'telegram\.me/',
        ]
        return any(re.search(pattern, text, re.IGNORECASE) for pattern in telegram_patterns)
    
    @staticmethod
    def check_content(text: str) -> tuple[bool, list[str]]:
        """
        Комплексная проверка контента
        
        Returns:
            (is_safe, list_of_issues)
        """
        issues = []

        if ContentFilter.contains_urls(text):
            issues.append("обнаружены URL-ссылки")
        
        if ContentFilter.contains_telegram_links(text):
            issues.append("обнаружены ссылки на Telegram-каналы/боты")
        
        return len(issues) == 0, issues
