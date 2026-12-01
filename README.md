# Умный город — экосистема микросервисов

Распределённая система управления городской инфраструктурой, состоящая из 6 независимых микросервисов, клиентского веб-приложения на Vue 3 и единого reverse-proxy шлюза на базе Nginx.

## Участники команды

- Столбов Илья
- Имыгинова Виктория
- Корешкова Валерия
- Ильина Елизавета

## Архитектура

Все внешние запросы проходят через единую точку входа **Nginx** (порт `8088`), который раздаёт статику фронтенда и маршрутизирует API-запросы к внутренним контейнерам (порт `8000`).

| Сервис | Префикс в Nginx | База данных (PostgreSQL 16) | Назначение |
| :--- | :--- | :--- | :--- |
| Identity & Auth (`auth_service`) | `/api/auth/` | `identifyandauth` | Регистрация и авторизация пользователей (JWT), регистрация внутренних сервисов |
| Transport (`transport_service`) | `/api/transport/` | `transport` | Мониторинг транспорта, парковки, бронирование и отмена мест |
| Utility (`utility_service`) | `/api/utility/` | `utility` | Приём заявок ЖКХ, фильтрация и отслеживание истории статусов |
| Environment (`environment_service`) | `/api/environment/` | `environment` | Реестр экологических датчиков и сбор показаний |
| Billing & Payment (`billing_service`) | `/api/billing/` | `billing` | Выставление счетов, проведение платежей и обработка webhook |
| Notification (`notification_service`) | `/api/notification/` | `notification` | Фоновая очередь и централизованная отправка уведомлений (push, email) |

## Технологии

- **Python + FastAPI** (Uvicorn) — реализация REST API микросервисов
- **SQLAlchemy (Async) + asyncpg** — асинхронная работа с базами данных
- **PostgreSQL 16** — 6 изолированных баз данных в отдельных контейнерах
- **HTTPX** — асинхронные межсервисные HTTP-запросы
- **JWT & Internal API Keys** — аутентификация пользователей и защита внутренних эндпоинтов
- **Vue 3 + Vue Router** — одностраничное клиентское приложение (SPA)
- **Nginx** — API Gateway и раздача фронтенда
- **Docker & Docker Compose** — оркестрация сервисов, healthcheck-проверки и хранение данных в volumes

## Структура проекта

```text
smart_city_study_project/
├── frontend/                  # Клиентское приложение на Vue 3
├── services/
│   ├── auth-service/          # Сервис аутентификации и управления пользователями
│   ├── transport-service/     # Сервис транспорта и бронирования парковок
│   ├── utility-service/       # Сервис обработки заявок ЖКХ
│   ├── environment-service/   # Сервис экологического мониторинга
│   ├── billing-service/       # Биллинг и обработка платежей
│   └── notification-service/  # Сервис уведомлений
├── docker-compose.yaml        # Описание всех микросервисов, БД и сетей
├── nginx.conf                 # Конфигурация маршрутизации и проксирования
└── .env.example               # Шаблон переменных окружения
```

## Принципы

- У каждого микросервиса — собственная база данных (database per service)
- Прямые соединения между базами данных разных сервисов запрещены
- Взаимодействие между сервисами осуществляется исключительно через HTTP REST API
- Аутентификация через JWT: `auth_service` выдаёт токен, остальные сервисы проверяют пользователя через `GET /users/me`
- Внутренние межсервисные вызовы защищены заголовком `X-Internal-Api-Key` и процедурой регистрации сервисов при старте
- Логирование ключевых операций и обработка ошибок с корректными HTTP-статусами (`400`, `401`, `403`, `404`, `409`, `503`)

## Запуск

### Требования

- Docker
- Docker Compose

### Порядок запуска

1. Клонируйте репозиторий и перейдите в директорию проекта:
   ```bash
   git clone https://github.com/yanetorch/smart_city_study_project.git
   cd smart_city_study_project
   ```

2. Создайте файл `.env` на основе `.env.example` и задайте токены для межсервисного взаимодействия:
   ```bash
   cp .env.example .env
   ```
   Пример содержимого `.env`:
   ```env
   SERVICE_REGISTRATION_TOKEN=your-secret-registration-token
   INTERNAL_API_KEY=your-secret-internal-api-key
   ```

3. Соберите и запустите все контейнеры в фоновом режиме:
   ```bash
   docker-compose up --build -d
   ```

4. Дождитесь инициализации баз данных (настроены `healthcheck` с проверкой `pg_isready`). Таблицы создаются автоматически при старте приложений через SQLAlchemy.

5. Откройте веб-интерфейс в браузере:
   - **Дашборд приложения:** `http://localhost:8088`
   - **Swagger UI (например, для Auth):** `http://localhost:8088/api/auth/docs`

## API

### Identity & Auth (`/api/auth`)

| Метод | Путь | Авторизация | Описание |
| :--- | :--- | :--- | :--- |
| POST | `/register` | — | Регистрация нового пользователя |
| POST | `/login` | — | Аутентификация и выдача JWT-токена |
| GET | `/users/me` | JWT | Получение профиля текущего пользователя |
| GET | `/users/{user_id}` | JWT | Получение публичного профиля пользователя |
| GET | `/users` | Service Key | Получение списка всех пользователей |
| GET | `/users/internal/{user_id}` | Service Key | Внутренний запрос данных пользователя (для рассылок) |
| POST | `/internal/services/register` | Reg Token | Регистрация микросервиса при старте |

### Transport (`/api/transport`)

| Метод | Путь | Авторизация | Описание |
| :--- | :--- | :--- | :--- |
| GET | `/vehicles` | — | Список транспорта с координатами (фильтры: `type`, `route`, `status`) |
| GET | `/vehicles/{vehicle_id}` | — | Информация о конкретном транспортном средстве |
| GET | `/parking` | — | Список парковок с актуальным числом свободных мест |
| GET | `/parking/{parking_id}` | — | Детальная информация о парковке |
| POST | `/parking/{parking_id}/reserve` | JWT | Бронирование парковочного места |
| GET | `/reservations/my` | JWT | Список активных бронирований текущего пользователя |
| POST | `/reservations/{reservation_id}/cancel` | JWT | Отмена бронирования и освобождение места |

### Utility (`/api/utility`)

| Метод | Путь | Авторизация | Описание |
| :--- | :--- | :--- | :--- |
| POST | `/issues` | JWT | Создание новой заявки ЖКХ |
| GET | `/issues` | JWT | Список заявок (фильтры: `status`, `category`, `mine`) |
| GET | `/issues/{issue_id}` | JWT | Детали заявки с историей изменения статусов |
| PUT | `/issues/{issue_id}` | JWT | Обновление статуса заявки с комментарием |

### Environment (`/api/environment`)

| Метод | Путь | Авторизация | Описание |
| :--- | :--- | :--- | :--- |
| GET | `/sensors` | JWT | Список экологических датчиков |
| GET | `/sensors/{sensor_id}/data` | JWT | Получение показаний по конкретному датчику |
| POST | `/sensors` | JWT | Регистрация нового датчика |
| POST | `/sensors/data` | JWT | Передача новых показаний датчика |

### Billing & Payment (`/api/billing`)

| Метод | Путь | Авторизация | Описание |
| :--- | :--- | :--- | :--- |
| GET | `/accounts/{user_id}/invoices` | JWT | Получение счетов пользователя |
| POST | `/payments` | JWT | Оплата выставленного счёта |
| POST | `/payments/webhook/success` | — | Webhook подтверждения успешной оплаты |
| POST | `/invoices` | Internal Key | Внутренний эндпоинт создания счёта (идемпотентный по `external_id`) |

### Notification (`/api/notification`)

| Метод | Путь | Авторизация | Описание |
| :--- | :--- | :--- | :--- |
| POST | `/notifications` | Internal Key | Внутренняя постановка уведомления в фоновую очередь (`202 Accepted`) |
| GET | `/notifications` | JWT | Получение списка уведомлений текущего пользователя |
| POST | `/notifications/{notification_id}/read` | JWT | Отметка уведомления как прочитанного |
| GET | `/health` | — | Проверка состояния сервиса |

## Демонстрация межсервисного взаимодействия

### Сквозная цепочка «Transport → Billing → Notification»

1. Клиент бронирует парковочное место: `POST /api/transport/parking/{parking_id}/reserve`.
2. **Transport Service** фиксирует бронь в `transport_db` и отправляет HTTP-запрос `POST /invoices` в **Billing Service** с заголовком `X-Internal-Api-Key`.
3. **Billing Service** создаёт счёт в `billing_db` со статусом `PENDING` и возвращает его `id` в **Transport Service**, который привязывает счёт к брони.
4. **Transport Service** отправляет запрос `POST /notifications` в **Notification Service**, который ставит уведомление о бронировании и выставленном счёте в фоновую очередь.
5. Клиент оплачивает счёт через `POST /api/billing/payments`: **Billing Service** переводит счёт в статус `PAID` и инициирует отправку чека/уведомления через **Notification Service**.

### Отказоустойчивость при межсервисных вызовах

| Вызывающий → Получатель | Запрос | Поведение при недоступности получателя |
| :--- | :--- | :--- |
| Transport, Utility, Billing, Environment, Notification → **Auth** | `GET /users/me` | Защищённая операция прерывается. При сетевой ошибке клиенту возвращается статус `503`. |
| Все сервисы → **Auth** (при старте) | `POST /internal/services/register` | Выполняются повторные попытки, затем ошибка фиксируется в журнале. Без регистрации служебный ключ сервиса не подтверждается. |
| Transport → **Billing** | `POST /invoices` | Бронь сохраняется в базе `transport`, но может остаться без номера счёта (`invoice_id = null`). |
| Transport, Utility, Billing → **Notification** | `POST /notifications` | Основная операция (бронь, заявка или платёж) уже зафиксирована. При сетевой ошибке клиент получает успешный результат основной операции. |
| Notification → **Auth** | `GET /users/internal/{id}` | Контактные данные для отправки email не получены, но push-уведомление сохраняется в личном списке пользователя. |
## Вторая лабораторная работа

[Модульный монолит — архитектура, запуск и демонстрация](smart-city-monolith/README.md)
