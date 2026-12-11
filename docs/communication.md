## Communication

Описание форматов сообщений, используемых при общении пользователей (customers) и поддержки (support).

### Жизненный цикл сообщений от пользователя

Пользователь использует терминал-клиент (src/zing/cli/customer.py) для подключения к системе поддержки (`ws://hostname:port/ws/customer`), работающей через WebSockets. При создании нового соединения генерируется `customer_session_id`. Данный параметр уникален для каждого WebSocket соединения (src/zing/cli/customer_app.py)

```json
{
    "user_id": 123456,
    "customer_session_id": "abc123",
    "text": "Hello!"
}
```

При подключении к `/ws/customer` worker пользователя сразу прикрепляет (`bind`) `routing_key="customer.{customer_session_id}"` к своей очереди `"customer_{worker_id}"` на все время активности сессии.

Первое сообщение от пользователя **не** содержит `routing_key`, поэтому оно отправляется с `routing_key="to_support"` в общую очередь *newcomers*. Сообщения из данной очереди читают worker'ы поддержки (src/zing/cli/support_app.py).

После того как пришел ответ на первое сообщение пользователя следующего вида, worker пользователя запоминает `support_session_id` и для следующих сообщений использует `routing_key="support.{customer_session_id}"`, адресуя их конкретному оператору:
```json
{
    "user_id": 123456,
    "customer_session_id": "abc123",
    "text": "Hello, how can I help you?",
    "support_session_id": "732def"
}
```

### Работа с сообщениями со стороны тех. поддержки

Сотрудник поддержки подключается к системе через терминал-клиент (src/zing/cli/support.py). Подключение (`ws://hostname:port/ws/support`) обеспечивает worker поддержки (src/zing/cli/support_app.py) через WebSockets. При создании нового подключения генерируется `support_session_id`, которое идентифицирует соединение.

Worker поддержки, в отличии от workers пользователя, работает сразу с двумя очередями: `"newcomers"` и `"support_{worker_id}"`. Очередь `newcomers` общая для всех worker'ов поддержки, сообщение читается только одним из worker'ов поддержки.

Worker поддержки получает сообщения из очереди `"support_{worker_id}"` вида:
```json
{
    "user_id": 123456,
    "customer_session_id": "abc123",
    "text": "Hello, I experience issues with XYZ",
    "support_session_id": "732def"
}
```

Для обработки данного сообщения worker поддержки сначала ищет активное WebSocket соединение с указанным `support_session_id`. Если такого соединения нет, сообщение кладется ещё раз в очередь `newcomers`, но уже без параметра `support_session_id`, чтобы его подхватил новый сотрудник поддержки.

Если WebSocket соединение терминал-клиента сотрудника поддержки активно, сообщение доставляется.

Когда оператор отвечает, его worker прикрепляет `routing_key="support.{customer_session_id}"` к своей очереди `"support_{worker_id}"` (на все время активности сессии пользователя) и публикует ответ с `routing_key="customer.{customer_session_id}"`.

### Worker'ы и очереди

Каждый Worker унаследован от BaseWorker и имеет свой `worker_id`, передаваемый в качестве входного параметра (чтобы при крушении не потерять свою очередь, в которой могли остаться сообщения). В зависимости от типа worker'а (пользователи или поддержка) имя очереди может быть или `"customer_{worker_id}"`, или `"support_{worker_id}"`.

Worker пользователя читает сообщения для отправки пользователям из очереди `"customer_{worker_id}"`, а сообщения, адресованные поддержке, отправляет с `routing_key="to_support"` (для первого сообщения) либо `support.{customer_session_id}` (когда оператор уже назначен). Во втором случае Exchange переадресует сообщение в очередь `"support_{worker_id}"` того worker'а поддержки, который ответил на сообщение из newcomers.

Worker поддержки читает сообщения для отправки сотрудникам поддержки из очереди `"support_{worker_id}"` (а также из `"newcomers"`, пока у него есть хотя бы один активный оператор), а сообщения пользователям отправляет с `routing_key="customer.{customer_session_id}"`.

### Сообщение пользователю, который вышел из чата

В случае, когда worker пользователя принимает сообщение для пользователя, для которого уже нет активного соединения, мы (на данном этапе развития проекта) намеренно игнорируем это сообщение, оставляя в коде комментарий вида:
```
# This undelivered message is ignored deliberately for the current state of the project.
# TODO: Consider storing that message in PostgreSQL when it's introduced.
```
