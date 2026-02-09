from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select, and_, or_, func
from typing import Optional, List
from datetime import datetime, timedelta

from database.models import Base, User, Post, AnonymousMessage, UserBlock, Report, SpamLog, StarDonation, UserStatus, PostStatus


class Database:
    """Класс для работы с базой данных"""
    
    def __init__(self, database_url: str):
        self.engine = create_async_engine(database_url, echo=False)
        self.session_maker = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
    
    async def init_db(self):
        """Инициализация базы данных"""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    
    async def get_session(self) -> AsyncSession:
        """Получить сессию БД"""
        async with self.session_maker() as session:
            return session
    
    # ========== USER OPERATIONS ==========
    
    async def get_user_by_telegram_id(self, telegram_id: int) -> Optional[User]:
        """Получить пользователя по Telegram ID"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            return result.scalar_one_or_none()
    
    async def get_user_by_nickname(self, nickname: str) -> Optional[User]:
        """Получить пользователя по псевдониму"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User).where(User.nickname == nickname)
            )
            return result.scalar_one_or_none()
    
    async def create_user(self, telegram_id: int, username: Optional[str] = None) -> User:
        """Создать нового пользователя"""
        async with self.session_maker() as session:
            user = User(
                telegram_id=telegram_id,
                username=username,
                status=UserStatus.ACTIVE,
                promo_posts_left=0,
                autoposts_left=0
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user
    
    async def update_nickname(self, telegram_id: int, nickname: str) -> bool:
        """Обновить псевдоним пользователя"""
        async with self.session_maker() as session:
            user = await self.get_user_by_telegram_id(telegram_id)
            if not user:
                return False
            
            # Проверка уникальности
            existing = await self.get_user_by_nickname(nickname)
            if existing and existing.telegram_id != telegram_id:
                return False
            
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            user = result.scalar_one_or_none()
            if user:
                user.nickname = nickname
                user.nickname_last_change = datetime.utcnow()
                await session.commit()
                return True
            return False
    
    async def can_change_nickname(self, telegram_id: int, cooldown_days: int) -> bool:
        """Проверить, может ли пользователь сменить псевдоним"""
        user = await self.get_user_by_telegram_id(telegram_id)
        if not user or not user.nickname_last_change:
            return True
        
        time_passed = datetime.utcnow() - user.nickname_last_change
        return time_passed.days >= cooldown_days

    async def add_promo_posts(self, telegram_id: int, count: int = 1) -> bool:
        """Добавить рекламные посты пользователю"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            user = result.scalar_one_or_none()
            if not user:
                return False
            user.promo_posts_left += count
            await session.commit()
            return True

    async def add_autoposts(self, telegram_id: int, count: int = 1) -> bool:
        """Добавить автопосты пользователю"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            user = result.scalar_one_or_none()
            if not user:
                return False
            user.autoposts_left += count
            await session.commit()
            return True

    async def consume_promo_post(self, telegram_id: int) -> bool:
        """Потратить рекламный пост"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            user = result.scalar_one_or_none()
            if not user or user.promo_posts_left <= 0:
                return False
            user.promo_posts_left -= 1
            await session.commit()
            return True

    async def consume_autopost(self, telegram_id: int) -> bool:
        """Потратить автопост"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            user = result.scalar_one_or_none()
            if not user or user.autoposts_left <= 0:
                return False
            user.autoposts_left -= 1
            await session.commit()
            return True
    
    async def block_user(self, telegram_id: int) -> bool:
        """Глобально заблокировать пользователя"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            user = result.scalar_one_or_none()
            if user:
                user.status = UserStatus.BLOCKED
                await session.commit()
                return True
            return False
    
    async def unblock_user(self, telegram_id: int) -> bool:
        """Разблокировать пользователя"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            user = result.scalar_one_or_none()
            if user:
                user.status = UserStatus.ACTIVE
                await session.commit()
                return True
            return False

    async def clear_user_blocks(self, telegram_id: int) -> bool:
        """Удалить все блокировки, связанные с пользователем"""
        async with self.session_maker() as session:
            user = await self.get_user_by_telegram_id(telegram_id)
            if not user:
                return False
            
            await session.execute(
                UserBlock.__table__.delete().where(
                    or_(
                        UserBlock.blocker_id == user.id,
                        UserBlock.blocked_id == user.id
                    )
                )
            )
            await session.commit()
            return True
    
    async def get_all_nicknames(self) -> List[str]:
        """Получить все активные псевдонимы"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(User.nickname).where(
                    and_(
                        User.nickname.isnot(None),
                        User.status == UserStatus.ACTIVE
                    )
                )
            )
            return [row[0] for row in result.all()]
    
    # ========== POST OPERATIONS ==========
    
    async def create_post(
        self,
        author_id: int,
        content: str,
        media_type: Optional[str] = None,
        media_ids: Optional[str] = None,
        is_promo: bool = False
    ) -> Post:
        """Создать новый пост"""
        async with self.session_maker() as session:
            user = await self.get_user_by_telegram_id(author_id)
            if not user:
                raise ValueError("User not found")
            
            post = Post(
                author_id=user.id,
                content=content,
                media_type=media_type,
                media_ids=media_ids,
                status=PostStatus.PENDING,
                is_promo=is_promo
            )
            session.add(post)
            await session.commit()
            await session.refresh(post)
            return post
    
    async def approve_post(self, post_id: int, channel_message_id: int) -> bool:
        """Одобрить пост"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(Post).where(Post.id == post_id)
            )
            post = result.scalar_one_or_none()
            if post:
                post.status = PostStatus.APPROVED
                post.moderated_at = datetime.utcnow()
                post.channel_message_id = channel_message_id
                await session.commit()
                return True
            return False
    
    async def reject_post(self, post_id: int) -> bool:
        """Отклонить пост"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(Post).where(Post.id == post_id)
            )
            post = result.scalar_one_or_none()
            if post:
                post.status = PostStatus.REJECTED
                post.moderated_at = datetime.utcnow()
                await session.commit()
                return True
            return False
    
    async def get_post_with_author(self, post_id: int) -> Optional[Post]:
        """Получить пост с данными автора"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(Post).where(Post.id == post_id)
            )
            post = result.scalar_one_or_none()
            if post:
                # Загружаем автора
                await session.refresh(post, ['author'])
            return post
    
    # ========== ANONYMOUS MESSAGE OPERATIONS ==========
    
    async def create_anonymous_message(
        self,
        sender_telegram_id: int,
        receiver_telegram_id: int,
        content: str,
        media_type: Optional[str] = None,
        media_id: Optional[str] = None,
        caption: Optional[str] = None
    ) -> Optional[AnonymousMessage]:
        """Создать анонимное сообщение"""
        async with self.session_maker() as session:
            sender = await self.get_user_by_telegram_id(sender_telegram_id)
            receiver = await self.get_user_by_telegram_id(receiver_telegram_id)
            
            if not sender or not receiver:
                return None
            
            message = AnonymousMessage(
                sender_id=sender.id,
                receiver_id=receiver.id,
                content=content,
                media_type=media_type,
                media_id=media_id,
                caption=caption
            )
            session.add(message)
            await session.commit()
            await session.refresh(message)
            return message
    
    async def get_message_by_id(self, message_id: int) -> Optional[AnonymousMessage]:
        """Получить сообщение по ID"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(AnonymousMessage).where(AnonymousMessage.id == message_id)
            )
            message = result.scalar_one_or_none()
            if message:
                await session.refresh(message, ['sender', 'receiver'])
            return message
    
    # ========== BLOCK OPERATIONS ==========
    
    async def is_blocked(self, blocker_telegram_id: int, blocked_telegram_id: int) -> bool:
        """Проверить, заблокирован ли пользователь"""
        async with self.session_maker() as session:
            blocker = await self.get_user_by_telegram_id(blocker_telegram_id)
            blocked = await self.get_user_by_telegram_id(blocked_telegram_id)
            
            if not blocker or not blocked:
                return False
            
            result = await session.execute(
                select(UserBlock).where(
                    and_(
                        UserBlock.blocker_id == blocker.id,
                        UserBlock.blocked_id == blocked.id
                    )
                )
            )
            return result.scalar_one_or_none() is not None
    
    async def block_user_by_message(
        self,
        message_id: int,
        blocker_telegram_id: int
    ) -> bool:
        """Заблокировать пользователя на основе сообщения"""
        async with self.session_maker() as session:
            message = await self.get_message_by_id(message_id)
            if not message:
                return False
            
            blocker = await self.get_user_by_telegram_id(blocker_telegram_id)
            if not blocker or blocker.id != message.receiver_id:
                return False
            
            # Проверка существующей блокировки
            existing = await session.execute(
                select(UserBlock).where(
                    and_(
                        UserBlock.blocker_id == message.receiver_id,
                        UserBlock.blocked_id == message.sender_id
                    )
                )
            )
            if existing.scalar_one_or_none():
                return True  # Уже заблокирован
            
            block = UserBlock(
                blocker_id=message.receiver_id,
                blocked_id=message.sender_id
            )
            session.add(block)
            await session.commit()
            return True

    async def unblock_user_by_telegram_id(self, blocker_telegram_id: int, blocked_telegram_id: int) -> bool:
        """Разблокировать пользователя (локально)"""
        async with self.session_maker() as session:
            blocker = await self.get_user_by_telegram_id(blocker_telegram_id)
            blocked = await self.get_user_by_telegram_id(blocked_telegram_id)
            
            if not blocker or not blocked:
                return False
            
            result = await session.execute(
                select(UserBlock).where(
                    and_(
                        UserBlock.blocker_id == blocker.id,
                        UserBlock.blocked_id == blocked.id
                    )
                )
            )
            block = result.scalar_one_or_none()
            if not block:
                return False
            
            await session.delete(block)
            await session.commit()
            return True

    async def get_blocked_users(self, blocker_telegram_id: int) -> list[User]:
        """Получить список заблокированных пользователем"""
        async with self.session_maker() as session:
            blocker = await self.get_user_by_telegram_id(blocker_telegram_id)
            if not blocker:
                return []
            
            result = await session.execute(
                select(User)
                .join(UserBlock, User.id == UserBlock.blocked_id)
                .where(UserBlock.blocker_id == blocker.id)
                .order_by(User.nickname.asc().nulls_last())
            )
            return result.scalars().all()
    
    # ========== REPORT OPERATIONS ==========
    
    async def create_report(
        self,
        message_id: int,
        reporter_telegram_id: int
    ) -> Optional[Report]:
        """Создать жалобу"""
        async with self.session_maker() as session:
            message = await self.get_message_by_id(message_id)
            if not message:
                return None
            
            reporter = await self.get_user_by_telegram_id(reporter_telegram_id)
            if not reporter or reporter.id != message.receiver_id:
                return None
            
            # Проверка существующей жалобы
            existing = await session.execute(
                select(Report).where(
                    and_(
                        Report.message_id == message_id,
                        Report.reporter_id == reporter.id
                    )
                )
            )
            if existing.scalar_one_or_none():
                return None  # Жалоба уже существует
            
            report = Report(
                message_id=message_id,
                reporter_id=reporter.id,
                reported_id=message.sender_id
            )
            session.add(report)
            await session.commit()
            await session.refresh(report)
            return report
    
    # ========== SPAM PROTECTION ==========
    
    async def log_action(self, telegram_id: int, action_type: str):
        """Залогировать действие пользователя"""
        async with self.session_maker() as session:
            user = await self.get_user_by_telegram_id(telegram_id)
            if not user:
                return
            
            log = SpamLog(user_id=user.id, action_type=action_type)
            session.add(log)
            await session.commit()
    
    async def check_spam(
        self,
        telegram_id: int,
        action_type: str,
        threshold: int,
        time_window_minutes: int = 1
    ) -> bool:
        """Проверить на спам (True = спам обнаружен)"""
        async with self.session_maker() as session:
            user = await self.get_user_by_telegram_id(telegram_id)
            if not user:
                return False
            
            time_threshold = datetime.utcnow() - timedelta(minutes=time_window_minutes)
            
            result = await session.execute(
                select(func.count(SpamLog.id)).where(
                    and_(
                        SpamLog.user_id == user.id,
                        SpamLog.action_type == action_type,
                        SpamLog.created_at >= time_threshold
                    )
                )
            )
            count = result.scalar()
            return count >= threshold

    async def get_last_action_time(self, telegram_id: int, action_type: str) -> Optional[datetime]:
        """Получить время последнего действия пользователя"""
        async with self.session_maker() as session:
            user = await self.get_user_by_telegram_id(telegram_id)
            if not user:
                return None
            
            result = await session.execute(
                select(SpamLog.created_at)
                .where(
                    and_(
                        SpamLog.user_id == user.id,
                        SpamLog.action_type == action_type
                    )
                )
                .order_by(SpamLog.created_at.desc())
                .limit(1)
            )
            return result.scalar_one_or_none()

    # ========== DONATIONS (TELEGRAM STARS) ==========

    async def create_star_donation(
        self,
        telegram_id: int,
        amount: int,
        currency: str,
        invoice_payload: Optional[str],
        telegram_payment_charge_id: str,
        provider_payment_charge_id: Optional[str]
    ) -> Optional[StarDonation]:
        """Создать запись о донате Stars"""
        async with self.session_maker() as session:
            user = await self.get_user_by_telegram_id(telegram_id)
            if not user:
                return None
            
            donation = StarDonation(
                user_id=user.id,
                amount=amount,
                currency=currency,
                invoice_payload=invoice_payload,
                telegram_payment_charge_id=telegram_payment_charge_id,
                provider_payment_charge_id=provider_payment_charge_id
            )
            session.add(donation)
            await session.commit()
            await session.refresh(donation)
            return donation

    async def get_monthly_stars_total(self, year: int, month: int) -> int:
        """Получить сумму донатов Stars за месяц"""
        async with self.session_maker() as session:
            start = datetime(year, month, 1)
            if month == 12:
                end = datetime(year + 1, 1, 1)
            else:
                end = datetime(year, month + 1, 1)
            
            result = await session.execute(
                select(func.coalesce(func.sum(StarDonation.amount), 0)).where(
                    and_(
                        StarDonation.created_at >= start,
                        StarDonation.created_at < end,
                        StarDonation.currency == "XTR"
                    )
                )
            )
            return int(result.scalar() or 0)

    async def get_star_donation_by_charge_id(self, telegram_payment_charge_id: str) -> Optional[StarDonation]:
        """Получить донат по Telegram payment charge id"""
        async with self.session_maker() as session:
            result = await session.execute(
                select(StarDonation).where(
                    StarDonation.telegram_payment_charge_id == telegram_payment_charge_id
                )
            )
            return result.scalar_one_or_none()
