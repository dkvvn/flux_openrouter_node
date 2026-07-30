# ComfyUI FLUX.2 OpenRouter Node

[English](README.md)

Генерируйте и редактируйте изображения с помощью всех моделей Black Forest Labs, доступных в OpenRouter. Узел обращается к OpenRouter только при явном запуске из ComfyUI и возвращает стандартный ComfyUI `IMAGE`; для просмотра или сохранения подключите Preview Image или Save Image.

## Поддерживаемые модели

| Модель | Лучше всего подходит для | Референсные изображения |
| --- | --- | ---: |
| `black-forest-labs/flux.2-klein-4b` | Быстрая и экономичная массовая генерация и обработка | 0–4 |
| `black-forest-labs/flux.2-max` | Максимальное качество, понимание промпта и стабильное редактирование | 0–8 |
| `black-forest-labs/flux.2-flex` | Сложный текст, типографика, мелкие детали и редактирование по нескольким референсам | 0–8 |
| `black-forest-labs/flux.2-pro` | Производственный баланс скорости, качества и надёжной генерации или обработки до 4 Мп | 0–8 |

Цены устанавливает OpenRouter; они зависят от модели, размера результата и количества мегапикселей в референсах. Перед генерацией проверьте актуальную информацию на [странице моделей Black Forest Labs](https://openrouter.ai/black-forest-labs).

## Установка

### ComfyUI Manager

1. Запустите ComfyUI и откройте **Manager**.
2. Выберите **Install Custom Nodes** (в некоторых версиях — **Custom Nodes Manager**).
3. Найдите `ComfyUI Flux OpenRouter Node` или `flux_openrouter_node` и нажмите **Install**.
4. Дождитесь завершения очереди установки, перезапустите ComfyUI и обновите страницу в браузере.

Если узел не появился в результатах поиска, откройте в Manager пункт **Install via Git URL** и укажите:

```text
https://github.com/dkvvn/flux_openrouter_node.git
```

Если Manager блокирует установку по Git URL или установку зависимостей, откройте его `config.ini` (точный путь отображается в логе запуска ComfyUI как **ComfyUI-Manager config path**) и включите параметры:

```ini
[default]
allow_git_url_install = true
allow_pip_install = true
```

Перезапустите ComfyUI и повторите установку. В актуальных версиях Manager этот файл обычно находится по пути `ComfyUI/user/__manager/config.ini`.

### Стандартная установка ComfyUI

Клонируйте узел в `ComfyUI/custom_nodes`, затем установите зависимости тем же интерпретатором Python, который запускает ComfyUI:

```bash
cd /path/to/ComfyUI/custom_nodes
git clone https://github.com/dkvvn/flux_openrouter_node.git
cd flux_openrouter_node
python -m pip install -e .
```

Если ComfyUI работает в виртуальном окружении, активируйте его перед выполнением этих команд. После установки перезапустите ComfyUI.

### Установка в Windows portable

Выполните команды из каталога `ComfyUI_windows_portable`. В официальной portable-сборке каталог называется `python_embeded`:

```powershell
git clone https://github.com/dkvvn/flux_openrouter_node.git .\ComfyUI\custom_nodes\flux_openrouter_node
.\python_embeded\python.exe -m pip install -e .\ComfyUI\custom_nodes\flux_openrouter_node
```

Перезапустите ComfyUI обычным portable-лаунчером. После запуска убедитесь, что пункт **OpenRouter/image → FLUX.2 via OpenRouter** появился в меню Add Node.

### Настройка API-ключа

Создайте ключ OpenRouter на странице [openrouter.ai/keys](https://openrouter.ai/keys). Задайте `OPENROUTER_API_KEY` в окружении, из которого запускается ComfyUI, либо подключите вход `api_key` узла генерации. Узел **Read Environment Variable** позволяет не сохранять секрет в JSON рабочего процесса или метаданных изображения.

Linux/macOS, из каталога ComfyUI:

```bash
export OPENROUTER_API_KEY="your-key"
python main.py
```

PowerShell, из каталога ComfyUI:

```powershell
$env:OPENROUTER_API_KEY = "your-key"
python main.py
```

Для Windows portable задайте переменную перед запуском лаунчера, чтобы ComfyUI унаследовал её:

```powershell
$env:OPENROUTER_API_KEY = "your-key"
.\run_nvidia_gpu.bat
```

Заданная таким способом переменная действует только в текущем сеансе терминала. Чтобы сохранить ключ после перезапуска, настройте его в службе, профиле оболочки, ярлыке или лаунчере, который запускает ComfyUI.

## Использование

1. Добавьте узел **OpenRouter/image → FLUX.2 via OpenRouter**.
2. Введите инструкции в многострочное поле `prompt` либо подключите `STRING` из другого узла к необязательному входу `prompt_input`. Подключённое значение заменяет текст из виджета. Для генерации по тексту промпт обязателен; при редактировании референсного изображения его можно оставить пустым.
3. При необходимости подключите `STRING` к `api_key`; иначе во время выполнения узел прочитает `OPENROUTER_API_KEY`.
4. Выберите модель, соотношение сторон, формат результата и seed.
5. Для редактирования подключите независимые источники напрямую к `image_1` … `image_8`. Опишите их роли в промпте, например: «скопируй стиль из изображения 1 и позу из изображения 2» или «объедини персонажей из изображений 1–3».
6. Подключите результат к Preview Image или Save Image и поставьте рабочий процесс в очередь.

Каждый нумерованный вход принимает одно изображение. Изображения могут иметь разные размеры, а порядок подключений сохраняется. Начинайте с `image_1` и не оставляйте пропусков. Klein 4B поддерживает не более четырёх референсов, а Max, Flex и Pro — не более восьми. Примеры прямого подключения нескольких изображений находятся в `example_workflows/flux2_flex_style_pose.json` и `example_workflows/flux2_pro_merge_images.json`.

### Чтение ключа из окружения

Добавьте **OpenRouter/config → Read Environment Variable** и подключите его выход к `api_key`. По умолчанию `variable_name` имеет значение `OPENROUTER_API_KEY`. Ключ считывается только при выполнении рабочего процесса и не сохраняется как значение виджета.

### Параметры

- **prompt:** необязательные многострочные инструкции по редактированию. Обязательны, если референсное изображение не подключено.
- **prompt_input:** необязательный подключаемый `STRING` из другого узла. Если вход подключён, его значение заменяет текст из виджета `prompt`.
- **aspect_ratio:** `1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `16:9`, `9:16`, `21:9` или `auto`.
- **output_format:** `png` или `jpeg`. Оба формата преобразуются в ComfyUI-изображение CPU `float32` BHWC.
- **seed:** передаётся в каждом запросе для воспроизводимости и явного сброса кэша ComfyUI. Меняйте seed, когда намерены выполнить ещё одну платную генерацию.
- **steps:** параметр BFL, передаваемый провайдеру. `0` исключает его из запроса; иначе допустимы значения 1–50.
- **guidance:** параметр BFL, передаваемый провайдеру. `0` исключает его из запроса; иначе допустимы значения 1,5–10.
- **safety_tolerance:** настройка модерации BFL от 0 (строже всего) до 5 (наименее строго).

Эквивалентный запрос OpenRouter:

```python
import os
import requests

response = requests.post(
    "https://openrouter.ai/api/v1/images",
    headers={
        "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
        "Content-Type": "application/json",
    },
    json={
        "model": "black-forest-labs/flux.2-pro",
        "prompt": "A serene mountain landscape at sunset with dramatic clouds",
        "aspect_ratio": "16:9",
        "output_format": "png",
        "n": 1,
        "seed": 42,
        "provider": {
            "options": {
                "black-forest-labs": {
                    "steps": 30,
                    "guidance": 3,
                    "safety_tolerance": 2,
                }
            }
        },
    },
    timeout=(10, 300),
)
response.raise_for_status()
image_base64 = response.json()["data"][0]["b64_json"]
```

## Стоимость, конфиденциальность и кэширование

- При выполнении узел отправляет OpenRouter и Black Forest Labs промпт, выбранные настройки и подключённые референсные изображения.
- Каждый запуск, результата которого нет в кэше, может списать средства OpenRouter. Узел не отправляет запросы во время импорта, чтения схемы или валидации.
- Узел никогда автоматически не повторяет платные POST-запросы. При тайм-ауте чтения результат неоднозначен: провайдер мог принять запрос, даже если ComfyUI не получил ответ.
- ComfyUI может повторно использовать кэшированный результат, если все фактические входы не изменились. Используйте seed, чтобы новая платная генерация всегда была осознанной.
- Узел не записывает в журнал и не сохраняет промпты, данные изображений, тела ответов или учётные данные.

## Устранение неполадок

- **`Connect api_key or set OPENROUTER_API_KEY`:** подключите строку с ключом или задайте переменную в процессе, запускающем ComfyUI, затем перезапустите ComfyUI.
- **401:** ключ недействителен или отключён.
- **402:** на счёте недостаточно средств или достигнут лимит расходов.
- **403:** отказ из-за разрешений, модерации или ограничений безопасности.
- **429/503:** подождите время, указанное в `Retry-After`, прежде чем вручную повторять запуск.
- **502:** ошибка модели или провайдера. Узел не повторяет запрос автоматически, поскольку генерация может быть платной.
- **Ошибка лимита референсов:** оставьте не более четырёх изображений для Klein 4B или не более восьми для остальных моделей.
- **Несколько изображений:** подключайте по одному источнику к каждому входу, начиная с `image_1`, без пропусков. Источники могут иметь разные размеры; лимит модели применяется к общему числу подключённых изображений.

## Разработка

Обычные тесты подменяют HTTP-транспорт и никогда не обращаются к OpenRouter:

```bash
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m pytest
python -m mypy .
pre-commit run --all-files
```

Тестов, выполняющих реальные платные запросы, нет.

## Источники

Реализация соответствует актуальным данным OpenRouter о возможностях моделей и документации выделенного Image API:

- [Модели Black Forest Labs в OpenRouter](https://openrouter.ai/black-forest-labs)
- [OpenRouter Image API](https://openrouter.ai/docs/guides/overview/multimodal/image-generation)
- [Редактирование изображений с FLUX.2](https://docs.bfl.ai/flux_2/flux2_image_editing)
- [Генерация изображений по тексту с FLUX.2](https://docs.bfl.ai/flux_2/flux2_text_to_image)
