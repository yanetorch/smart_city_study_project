# Умный город

Учебное приложение для просмотра транспорта и экологических показаний, бронирования парковок, подачи заявок ЖКХ и оплаты счетов.

**Участники команды:** Столбов Илья, Имыгинова Виктория, Корешкова Валерия, Ильина Елизавета.

## Запуск

Из каталога проекта при запущенном Docker выполните:

```sh
docker compose up --build -d
```

Откройте http://localhost:8088 и зарегистрируйтесь. Для демонстрации оплаты зарегистрируйте пользователя с логином `testuser`: для него подготовлены учебные счета. Пароль и адрес электронной почты задаются при регистрации. Для других новых пользователей список счетов может быть пустым.

Забронируйте место или создайте заявку ЖКХ. Полученное письмо можно открыть в локальном почтовом ящике Mailpit по адресу http://localhost:8025. В учебном окружении почта остаётся внутри стенда. Оплата имитирует учёт платежа, реальные деньги не списываются.

Журнал операций: `docker compose logs`. Остановка с сохранением данных: `docker compose down`.

## Сервисы

Серверная часть — Python, FastAPI и SQLAlchemy. Клиент — Vue 3. Nginx раздаёт клиент и проксирует HTTP-запросы. Auth, Transport, Utility, Environment и Billing используют независимые базы PostgreSQL. Notification хранит обращения и результат отправки в собственной SQLite на постоянном томе. Межсервисные обращения выполняются по HTTP.

| Сервис | Публичные пути через nginx |
|---|---|
| Auth | POST /api/auth/register, POST /api/auth/login, GET /api/auth/users/me, GET /api/auth/users/{id}, GET /api/auth/users |
| Transport | GET /api/transport/vehicles, GET /api/transport/parking, POST /api/transport/parking/{id}/reserve |
| Utility | POST и GET /api/utility/issues, PUT /api/utility/issues/{id} |
| Environment | GET /api/environment/sensors, GET /api/environment/sensors/{id}/data, POST /api/environment/sensors/data |
| Billing | GET /api/billing/accounts/{userId}/invoices, POST /api/billing/payments, POST /api/billing/payments/webhook/success |
| Notification | Внутренний POST /notifications, заголовок X-Internal-Api-Key |

Вход возвращает JWT для заголовка Authorization: Bearer. Для списка пользователей нужен заголовок X-API-Key со значением CONTACT_KEY, для webhook — X-API-Key со значением PAYMENT_KEY и параметр запроса invoice_id. Ключи учебного стенда заданы в Compose и переопределяются через переменные окружения.

Архив `database-design.zip` содержит схемы всех шести баз. Ссылки user_id между сервисами являются логическими, внешние ключи действуют только внутри одной базы.
