# Архитектура проекта

## Общая структура

```
gossip_bot/
├── bot.py                  # Точка входа, инициализация
├── config.py              # Конфигурация и загрузка .env
├── database/              # Работа с БД
│   ├── models.py         # SQLAlchemy модели
│   └── db.py            # Методы работы с БД
├── handlers/             # Обработчики команд и сообщений
│   ├── start.py         # Онбординг
│   ├── posts.py         # Создание и модерация постов
│   ├── messages.py      # Анонимные сообщения
│   ├── profile.py       # Профиль пользователя
│   ├── donations.py     # Донаты Telegram Stars
│   └── admin.py         # Админ-функции
├── middlewares/          # Промежуточная обработка
│   └── auth.py          # Проверка авторизации и спама
├── keyboards/            # Клавиатуры
│   └── reply.py         # Reply и Inline клавиатуры
├── states/              # FSM состояния
│   └── user_states.py   # Состояния пользователя
└── utils/               # Утилиты
    └── validators.py    # Валидация и фильтры
```

## Слои приложения

### 1. Entry Point (bot.py)
- Инициализация бота и диспетчера
- Подключение к БД
- Регистрация middlewares и handlers
- Запуск polling

### 2. Configuration (config.py)
- Загрузка переменных окружения
- Dataclass конфигурация
- Валидация настроек

### 3. Database Layer (database/)

#### models.py
Модели данных:
- `User` - пользователи
- `Post` - посты для канала
- `AnonymousMessage` - анонимные сообщения
- `UserBlock` - блокировки между пользователями
- `Report` - жалобы
- `SpamLog` - логи для антиспама
- `StarDonation` - донаты Telegram Stars

Связи:
```
User 1:N Post (один пользователь → много постов)
User 1:N AnonymousMessage (отправитель)
User 1:N AnonymousMessage (получатель)
User 1:N UserBlock (блокирующий)
User 1:N UserBlock (заблокированный)
AnonymousMessage 1:N Report
```

#### db.py
Методы работы с БД:
- CRUD операции для всех моделей
- Проверки (блокировки, спам, cooldown)
- Транзакционная логика

### 4. Handlers Layer (handlers/)

#### Маршрутизация
```
/start → start.py          - Онбординг
📝 Написать пост → posts.py - Создание поста
💬 Написать анонимно → messages.py - Анонимные сообщения
⚙️ Профиль → profile.py    - Управление профилем
💰 Поддержать проект → donations.py - Донаты Stars
Callback queries → соответствующие handlers
```

#### Состояния (FSM)
```
OnboardingStates:
  - waiting_for_nickname

PostStates:
  - waiting_for_content

MessageStates:
  - waiting_for_content
  - waiting_for_recipient

ProfileStates:
  - waiting_for_new_nickname
```

### 5. Middleware Layer (middlewares/)

#### AuthMiddleware
Выполняется перед каждым handler:
1. Проверка существования пользователя
2. Проверка наличия псевдонима
3. Проверка глобальной блокировки
4. Добавление user в context

#### SpamProtectionMiddleware
Антиспам проверки:
1. Определение типа действия
2. Подсчёт действий за временное окно
3. Блокировка при превышении лимита

### 6. Business Logic Layer (utils/)

#### Validators
- `validate_nickname()` - валидация псевдонима
- `validate_post_content()` - валидация поста
- `validate_message_content()` - валидация сообщения

#### ContentFilter
- `contains_urls()` - проверка URL
- `contains_telegram_links()` - проверка TG-ссылок
- `check_content()` - комплексная проверка

## Потоки данных

### Поток создания поста

```
Пользователь
    ↓ (отправляет контент)
PostStates.waiting_for_content
    ↓
Validation (validators.py)
    ↓
ContentFilter.check_content()
    ↓
db.create_post() → сохранение в БД
    ↓
Отправка администратору с клавиатурой
    ↓
Администратор нажимает кнопку
    ↓
approve_post_callback / reject_post_callback
    ↓
db.approve_post() / db.reject_post()
    ↓
Публикация в канал (если одобрено)
    ↓
Уведомление автора
```

### Поток анонимного сообщения

```
Пользователь
    ↓
MessageStates.waiting_for_content
    ↓
Validation
    ↓
MessageStates.waiting_for_recipient
    ↓
Выбор получателя (вручную/из списка)
    ↓
Проверки:
  - db.is_blocked() - не заблокирован?
  - sender != receiver - не самому себе?
    ↓
db.create_anonymous_message()
    ↓
Отправка получателю с кнопками:
  [🚫 Заблокировать] [⚠️ Пожаловаться]
    ↓
Копия администратору
```

### Поток блокировки

```
Получатель получает сообщение
    ↓
Нажимает "🚫 Заблокировать"
    ↓
block_sender_callback
    ↓
db.block_user_by_message(message_id)
    ↓
Создаётся запись в user_blocks:
  blocker_id = receiver.id
  blocked_id = sender.id
    ↓
При попытке отправить сообщение:
  db.is_blocked() → True
  → сообщение блокируется
```

### Поток жалобы

```
Получатель получает сообщение
    ↓
Нажимает "⚠️ Пожаловаться"
    ↓
report_message_callback
    ↓
db.create_report(message_id)
    ↓
Проверка: одна жалоба на сообщение
    ↓
Отправка администратору с данными:
  - Отправитель (нарушитель)
  - Получатель (жалобщик)
  - Содержимое сообщения
  - Кнопки: [🚫 Заблокировать] [✅ Игнорировать]
    ↓
Администратор принимает решение
    ↓
admin_block_user / admin_ignore
```

## Защита и безопасность

### Уровни защиты

1. **Middleware уровень**
   - AuthMiddleware - проверка доступа
   - SpamProtectionMiddleware - антиспам

2. **Validation уровень**
   - Validators - корректность данных
   - ContentFilter - запрещённый контент

3. **Database уровень**
   - UNIQUE constraints
   - Foreign keys
   - Индексы для производительности

4. **Application уровень**
   - Проверка блокировок перед отправкой
   - Cooldown на смену псевдонима
   - Ограничение частоты действий

### Антиспам система

```python
SpamLog:
  user_id → action_type → created_at

Алгоритм:
  1. Логирование действия
  2. Подсчёт действий за последнюю минуту
  3. Если count >= threshold → блокировка
  4. Очистка старых записей (автоматически через индекс)
```

## Масштабирование

### Текущая архитектура
- Single instance
- MemoryStorage для FSM
- PostgreSQL с connection pooling

### Для масштабирования
1. **Redis для FSM**
   ```python
   from aiogram.fsm.storage.redis import RedisStorage
   storage = RedisStorage.from_url('redis://localhost:6379/0')
   ```

2. **Multiple instances**
   - Webhook вместо polling
   - Nginx для балансировки
   - Shared Redis storage

3. **Database optimization**
   - Connection pooling
   - Read replicas
   - Кэширование частых запросов

## Ключевые решения

### 1. PostgreSQL вместо SQLite
✅ Конкурентный доступ
✅ Транзакции
✅ Производительность
✅ Надёжность

### 2. FSM для всех состояний
✅ Чистая логика
✅ Управление flow
✅ Отмена действий

### 3. Middleware для проверок
✅ Централизованная логика
✅ Повторное использование
✅ Единая точка контроля

### 4. Копии администратору
✅ Полный аудит
✅ Быстрая модерация
✅ Доказательства нарушений

### 5. Локальные + глобальные блокировки
✅ Гибкость
✅ Контроль пользователей
✅ Защита от абьюза

## Возможные улучшения

### Краткосрочные
- [ ] Обработка медиа-групп
- [ ] Статистика для админа
- [ ] Резервное копирование БД

### Среднесрочные
- [ ] Redis для FSM
- [ ] Webhook вместо polling
- [ ] Rate limiting per user

### Долгосрочные
- [ ] Микросервисная архитектура
- [ ] Машинное обучение для модерации
- [ ] Аналитика и метрики
