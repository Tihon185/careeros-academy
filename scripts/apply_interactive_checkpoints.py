#!/usr/bin/env python3
"""Add spaced, protected true/false knowledge checks to all CareerOS lessons.

Run:
  python scripts/apply_interactive_checkpoints.py --apply
  python scripts/apply_interactive_checkpoints.py --check

Every new answer key is stored under private/ and is never sent to learners.
The script is intentionally explicit: a new lesson requires an authored check.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "course-packages"

# statement, correct option id, learner-facing explanation
CHECKS: dict[str, tuple[str, str, str]] = {
    "agile-refinement": (
        "Definition of Ready — это локальная договорённость команды о том, когда элемент достаточно подготовлен к работе, а не универсальный стандарт для всех команд.",
        "true",
        "DoR команда настраивает под свой продукт и риски; Scrum не предписывает единственный обязательный шаблон Definition of Ready.",
    ),
    "agile-jira": (
        "Статус Blocked полезен для управления только тогда, когда понятны причина блокировки, зависимость и следующий шаг.",
        "true",
        "Само название статуса не снимает блокировку: команде нужны причина, ответственная сторона и действие для разблокировки.",
    ),
    "agile-change": (
        "Cycle time обычно измеряют от появления идеи в backlog до момента, когда результат впервые доступен пользователю.",
        "false",
        "Это ближе к lead time; cycle time обычно считают от начала активной работы над элементом до его завершения.",
    ),
    "agile-story-mapping": (
        "Вертикальный slice должен давать пользователю законченную, проверяемую ценность, даже если функциональность такого среза ограничена.",
        "true",
        "Вертикальный срез проходит через необходимые слои решения и позволяет проверить пользовательский outcome, а не только готовность одного технического слоя.",
    ),
    "agile-flow-metrics": (
        "Throughput показывает число элементов работы, завершённых за заданный интервал, а не объём незавершённой работы.",
        "true",
        "Throughput — количество завершённых элементов за период; незавершённая работа измеряется как WIP.",
    ),
    "api-semantics": (
        "Повтор GET-запроса не должен менять состояние ресурса на сервере.",
        "true",
        "GET предназначен для безопасного чтения; его семантика не предполагает изменения состояния ресурса.",
    ),
    "api-contract": (
        "Cursor pagination использует позицию продолжения, чтобы клиент мог запрашивать следующую страницу на основе стабильной точки в наборе результатов.",
        "true",
        "Cursor хранит позицию или ключ продолжения и помогает стабильнее переходить к следующей странице в изменяющемся наборе данных.",
    ),
    "api-resilience": (
        "Authentication подтверждает личность или субъект запроса, а authorization определяет доступные ему действия и ресурсы.",
        "true",
        "Authentication отвечает на вопрос «кто?», authorization — на вопрос «что разрешено?».",
    ),
    "api-security-auth": (
        "Успешная authentication сама по себе гарантирует пользователю доступ к любому объекту в системе.",
        "false",
        "После аутентификации сервер всё равно проверяет authorization и права на конкретный объект; подмена ID не должна давать доступ.",
    ),
    "api-webhooks-retries": (
        "Повторная доставка webhook с тем же event_id не должна повторно создавать бизнес-эффект.",
        "true",
        "Обработчик должен обеспечивать идемпотентность или дедупликацию по идентификатору события, чтобы повторная доставка не дублировала действие.",
    ),
    "bpmn-collab": (
        "Sequence Flow задаёт порядок внутри процесса, а Message Flow показывает обмен сообщениями между разными участниками (Pools).",
        "true",
        "Sequence Flow не пересекает границы Pool; обмен между участниками моделируется Message Flow.",
    ),
    "bpmn-events": (
        "Inclusive Gateway в BPMN выбирает ровно одну ветвь из нескольких доступных альтернатив.",
        "false",
        "Ровно одну альтернативу выбирает Exclusive Gateway; Inclusive Gateway может активировать одну или несколько ветвей по условиям.",
    ),
    "bpmn-improve": (
        "As-Is модель должна отражать фактическое течение процесса, включая реальные обходные пути и исключения, а не только формальный регламент.",
        "true",
        "As-Is фиксирует текущее наблюдаемое выполнение процесса, иначе анализ узких мест и отклонений будет неполным.",
    ),
    "bpmn-subprocess": (
        "Compensation в BPMN означает технический откат уже выполненного действия так, будто оно никогда не происходило.",
        "false",
        "Compensation моделирует отдельное компенсирующее действие с бизнес-смыслом; оно не стирает исторический факт выполнения.",
    ),
    "bpmn-kpi": (
        "Рост throughput сам по себе доказывает улучшение процесса, даже если доля ошибок и повторной работы выросла.",
        "false",
        "Throughput нужно смотреть вместе с качеством, WIP, cycle time и другими метриками; локальный рост объёма может скрывать ухудшение результата.",
    ),
    "job-case": (
        "До предложения решения для расплывчатой проблемы аналитику полезно уточнить цель, контекст и критерий успеха.",
        "true",
        "Без уточнения problem framing предложение может оптимизировать неверную проблему или измерять не тот outcome.",
    ),
    "job-cv": (
        "Самостоятельный учебный проект допустимо описать как коммерческую работу в компании, если в нём использовались реальные технологии.",
        "false",
        "Тип опыта нужно обозначать честно: personal или learning project, а не коммерческую занятость; технологии не меняют характер опыта.",
    ),
    "job-pipeline": (
        "Число отправленных откликов само по себе достаточно, чтобы оценить эффективность поиска работы.",
        "false",
        "Нужны конверсии этапов, релевантность вакансий, интервью и обратная связь; количество откликов без контекста малоинформативно.",
    ),
    "job-technical-interview": (
        "Сильный ответ на case interview отделяет факты от предположений и показывает, как проверить предложенное решение.",
        "true",
        "Так интервьюер видит аналитическую структуру, неопределённость и способ проверки, а не только уверенное мнение.",
    ),
    "job-vacancy-analysis": (
        "Если вакансия называется Junior BA, её обязанности и обязательные требования можно не анализировать отдельно.",
        "false",
        "Title не гарантирует фактическое содержание роли; обязанности, must-have, язык и условия нужно разбирать отдельно.",
    ),
    "port-case": (
        "Сильный case study показывает контекст, личный вклад, ход решений и подтверждения, а не только красивый итоговый артефакт.",
        "true",
        "Читателю важно понять problem, роль автора, обоснование решений и evidence; один финальный скриншот этого не доказывает.",
    ),
    "port-evidence": (
        "Trade-off в аналитическом кейсе нужно описывать вместе с причиной выбора и последствиями отказа от альтернатив.",
        "true",
        "Trade-off — компромисс между вариантами; полезно показать критерии выбора и принятые последствия.",
    ),
    "port-capstone": (
        "Артефакты в одном capstone могут использовать разные ключевые идентификаторы и термины без последствий, если каждый документ понятен отдельно.",
        "false",
        "Capstone должен быть согласованным набором; разные ID и термины создают проблемы трассируемости и связности.",
    ),
    "portfolio-amp-case": (
        "Для самостоятельного продукта без подтверждённых метрик роста корректно обозначать гипотезы и только те результаты, которые действительно проверены.",
        "true",
        "Портфолио должно разделять гипотезу, выполненную работу и измеренный результат; нельзя приписывать неподтверждённый рост.",
    ),
    "portfolio-quality-review": (
        "Если поле указано как optional в User Story, но как required в API contract, противоречие можно игнорировать, потому что документы описывают разные уровни.",
        "false",
        "Различие может приводить к дефекту интеграции; необходимо выяснить правило, согласовать артефакты и синхронизировать критерии проверки.",
    ),
    "req-discovery": (
        "Одного интервью с пользователем достаточно, чтобы считать выявленную потребность подтверждённой для всей пользовательской группы.",
        "false",
        "Одно интервью даёт свидетельство отдельного сценария; распространённость и сегменты нужно проверять другими источниками и участниками.",
    ),
    "req-quality": (
        "Traceability должна позволять проследить связь между бизнес-целью, требованием, реализацией и способом проверки.",
        "true",
        "Такая цепочка помогает оценить покрытие, влияние изменений и наличие проверки для каждого требования.",
    ),
    "req-decomposition": (
        "Вертикальная декомпозиция означает разделить работу на технические слои: отдельно frontend, backend и database.",
        "false",
        "Такое разбиение является слоёвым; вертикальный slice проходит через необходимые слои и заканчивается проверяемой пользовательской ценностью.",
    ),
    "req-change-impact": (
        "При impact analysis изменения нужно проверять не только непосредственно изменяемое требование, но и связанные артефакты и зависимости.",
        "true",
        "Изменение может затронуть связанные требования, интерфейсы, данные, тесты, процессы и решения; нужно изучать цепочку зависимостей.",
    ),
    "req-validation": (
        "Verification проверяет соответствие спецификации формальным требованиям, а validation — решает ли предлагаемое решение реальную задачу пользователей.",
        "true",
        "Verification отвечает на вопрос, правильно ли мы построили решение по спецификации; validation — то ли решение мы построили для реальной потребности.",
    ),
    "sql-joins": (
        "После LEFT JOIN количество строк в результате всегда равно числу строк левой таблицы.",
        "false",
        "LEFT JOIN сохраняет unmatched строки слева, но может увеличить число строк при нескольких совпадениях справа (fan-out).",
    ),
    "sql-analytics": (
        "Window function добавляет расчёт по окну, сохраняя строки результата, в отличие от GROUP BY, который агрегирует строки в группы.",
        "true",
        "Window function вычисляет значения относительно соседних строк, но не схлопывает строки результата как обычная группировка.",
    ),
    "sql-quality": (
        "Если сумма заказов выросла после JOIN, первой проверкой должна быть кратность строк и grain соединения.",
        "true",
        "Fan-out может дублировать родительские суммы; нужно проверить ключи и уровень детализации до агрегирования.",
    ),
    "sql-ctes-window": (
        "ROW_NUMBER с неуникальным ORDER BY при совпадающих значениях сортировки гарантирует одинаковый порядок строк между запусками.",
        "false",
        "Для детерминированного порядка добавь уникальный tie-breaker; иначе порядок строк с равными значениями не гарантирован.",
    ),
    "sql-data-quality": (
        "В SQL для поиска отсутствующих значений используют условие IS NULL, а не сравнение = NULL.",
        "true",
        "NULL обрабатывается трёхзначной логикой; обычное сравнение = NULL не оценивается как TRUE, поэтому используют IS NULL.",
    ),
    "sys-context": (
        "System context diagram показывает систему, внешних участников и взаимодействия, но не детализирует внутреннюю реализацию компонентов.",
        "true",
        "Контекстная диаграмма устанавливает scope и соседей системы; внутренние компоненты раскрывают на других уровнях модели.",
    ),
    "sys-sequence": (
        "В sequence diagram фрагмент alt применяется для моделирования альтернативных ветвей сценария.",
        "true",
        "alt показывает альтернативные ветви с условиями; opt — необязательный фрагмент, loop — повторение.",
    ),
    "sys-data": (
        "Связь one-to-many между тренировкой и подходами означает, что каждый подход принадлежит ровно одной тренировке.",
        "true",
        "Одна тренировка может быть связана с несколькими подходами, а каждый подход ссылается на одну тренировку.",
    ),
    "sys-state": (
        "Команда CancelOrder и событие OrderCancelled обозначают одно и то же: запрос пользователя и подтверждённый системный факт.",
        "false",
        "Команда выражает намерение или запрос на действие; событие фиксирует уже произошедший факт изменения состояния.",
    ),
    "sys-integration": (
        "Полученный timeout доказывает, что удалённый сервис не выполнил операцию.",
        "false",
        "При timeout неизвестно, выполнил ли удалённый сервис операцию до потери ответа; нужен безопасный retry, idempotency или запрос состояния.",
    ),
}

def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def bump_patch(version: str) -> str:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        raise ValueError(f"Unsupported package version: {version}")
    major, minor, patch = (int(part) for part in match.groups())
    return f"{major}.{minor}.{patch + 1}"

def expected_block(lesson_id: str) -> dict[str, Any]:
    statement, correct_id, _ = CHECKS[lesson_id]
    return {
        "id": f"{lesson_id}-micro-check",
        "type": "true_false",
        "type_version": "1.0",
        "assessment_ref": f"{lesson_id}-micro-check",
        "payload": {
            "statement": statement,
            "options": [
                {"id": "true", "text": "Верно"},
                {"id": "false", "text": "Неверно"},
            ],
        },
    }

def expected_key(lesson_id: str) -> dict[str, Any]:
    _, correct_id, explanation = CHECKS[lesson_id]
    return {
        "kind": "true_false",
        "correct_option_id": correct_id,
        "explanation": explanation,
        "pass_threshold": 1,
    }

def insert_spaced_checks(blocks: list[dict[str, Any]], lesson_id: str) -> list[dict[str, Any]]:
    choices = [block for block in blocks if block.get("type") == "single_choice"]
    if len(choices) != 2:
        raise ValueError(f"{lesson_id}: expected exactly two existing single_choice blocks, found {len(choices)}")
    if sum(1 for block in blocks if block.get("type") == "worked_example") != 1:
        raise ValueError(f"{lesson_id}: expected exactly one worked_example block")

    arranged = [block for block in blocks if block.get("type") != "single_choice"]
    rich_positions = [i for i, block in enumerate(arranged) if block.get("type") == "rich_text"]
    if len(rich_positions) < 6:
        raise ValueError(f"{lesson_id}: at least six rich_text sections are required for spaced checks")

    # The first short check appears after the initial concept sections.
    arranged.insert(rich_positions[2] + 1, expected_block(lesson_id))

    # The first original multiple-choice question interrupts the later theory section.
    rich_positions = [i for i, block in enumerate(arranged) if block.get("type") == "rich_text"]
    arranged.insert(rich_positions[5] + 1, choices[0])

    # The second original question follows the worked example, as an applied checkpoint.
    example_position = next(i for i, block in enumerate(arranged) if block.get("type") == "worked_example")
    arranged.insert(example_position + 1, choices[1])
    return arranged

def validate_lesson(manifest: dict[str, Any], lesson: dict[str, Any], lesson_id: str) -> None:
    blocks = lesson.get("blocks", [])
    matches = [block for block in blocks if block.get("id") == f"{lesson_id}-micro-check"]
    if len(matches) != 1:
        raise ValueError(f"{lesson_id}: expected exactly one micro-check block")
    check = matches[0]
    expected = expected_block(lesson_id)
    if check != expected:
        raise ValueError(f"{lesson_id}: micro-check block does not match the authored definition")

    choices = [block for block in blocks if block.get("type") == "single_choice"]
    if len(choices) != 2:
        raise ValueError(f"{lesson_id}: expected two single_choice checkpoints")
    rich_positions = [i for i, block in enumerate(blocks) if block.get("type") == "rich_text"]
    if len(rich_positions) < 6:
        raise ValueError(f"{lesson_id}: expected at least six theory sections")
    check_position = blocks.index(check)
    if check_position != rich_positions[2] + 1:
        raise ValueError(f"{lesson_id}: micro-check must follow the third theory section")
    if blocks.index(choices[0]) != rich_positions[5] + 1:
        raise ValueError(f"{lesson_id}: first single-choice check must follow the sixth theory section")
    example_positions = [i for i, block in enumerate(blocks) if block.get("type") == "worked_example"]
    if len(example_positions) != 1 or blocks.index(choices[1]) != example_positions[0] + 1:
        raise ValueError(f"{lesson_id}: second single-choice check must follow the worked example")
    practice_positions = [i for i, block in enumerate(blocks) if block.get("type") == "practice_submission"]
    if len(practice_positions) != 1 or practice_positions[0] < blocks.index(choices[1]):
        raise ValueError(f"{lesson_id}: practical assignment must remain after the checkpoints")

    ref = f"{lesson_id}-micro-check"
    resource = next((r for r in manifest.get("private_resources", []) if r.get("id") == ref), None)
    if not resource or resource.get("kind") != "assessment":
        raise ValueError(f"{lesson_id}: missing protected assessment resource reference")
    resource_path = SOURCE_ROOT / manifest["_package_dir"] / resource["path"]
    if not resource_path.is_file():
        raise ValueError(f"{lesson_id}: protected assessment file is missing")
    stored_key = json.loads(resource_path.read_text(encoding="utf-8"))
    if stored_key != expected_key(lesson_id):
        raise ValueError(f"{lesson_id}: protected assessment key differs from the authored definition")
    option_ids = {option.get("id") for option in check["payload"].get("options", [])}
    if stored_key["correct_option_id"] not in option_ids:
        raise ValueError(f"{lesson_id}: protected answer key does not match visible options")

def process_package(package_dir: Path, apply: bool) -> tuple[int, str]:
    manifest_path = package_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["_package_dir"] = package_dir.name
    lesson_refs = [
        lesson_ref
        for module in manifest.get("modules", [])
        for lesson_ref in module.get("lessons", [])
    ]
    package_lesson_ids = {lesson_ref["id"] for lesson_ref in lesson_refs}
    unknown = package_lesson_ids - set(CHECKS)
    if unknown:
        raise ValueError(f"{package_dir.name}: add authored micro-checks for new lessons: {sorted(unknown)}")
    package_count = 0
    source_changed = False

    for lesson_ref in lesson_refs:
        lesson_path = package_dir / lesson_ref["file"]
        lesson = json.loads(lesson_path.read_text(encoding="utf-8"))
        lesson_id = lesson["lesson_id"]
        if lesson_id not in CHECKS:
            raise ValueError(f"{package_dir.name}: lesson id {lesson_id} is not in the authored check registry")
        block_id = f"{lesson_id}-micro-check"
        existing = [block for block in lesson.get("blocks", []) if block.get("id") == block_id]
        if not existing:
            lesson["blocks"] = insert_spaced_checks(lesson["blocks"], lesson_id)
            if apply:
                write_json(lesson_path, lesson)
            source_changed = True
        elif len(existing) != 1:
            raise ValueError(f"{lesson_id}: duplicate micro-check block id")

        expected = expected_block(lesson_id)
        if existing and existing[0] != expected:
            raise ValueError(f"{lesson_id}: existing micro-check differs from authored definition")

        ref = f"{lesson_id}-micro-check"
        relative_path = f"private/assessments/{ref}.json"
        protected_path = package_dir / relative_path
        key = expected_key(lesson_id)
        if not protected_path.exists():
            source_changed = True
            if apply:
                write_json(protected_path, key)
        elif json.loads(protected_path.read_text(encoding="utf-8")) != key:
            raise ValueError(f"{lesson_id}: protected assessment key already exists with different content")

        resources = manifest.setdefault("private_resources", [])
        if not any(resource.get("id") == ref for resource in resources):
            resources.append({"id": ref, "path": relative_path, "kind": "assessment"})
            source_changed = True

        required_types = manifest.setdefault("compatibility", {}).setdefault("required_block_types", [])
        if "true_false" not in required_types:
            required_types.append("true_false")
            source_changed = True

        package_count += 1

    current_version = manifest["package_version"]
    if source_changed:
        manifest["package_version"] = bump_patch(current_version)
        if apply:
            write_json(manifest_path, {key: value for key, value in manifest.items() if key != "_package_dir"})
            readme_path = package_dir / "README.md"
            if readme_path.exists():
                readme = readme_path.read_text(encoding="utf-8")
                updated = re.sub(
                    r"(course package v)\d+\.\d+\.\d+",
                    rf"\g<1>{manifest['package_version']}",
                    readme,
                    flags=re.IGNORECASE,
                )
                readme_path.write_text(updated, encoding="utf-8")
    elif apply:
        # Keep the README aligned if a previous run stopped after writing the manifest.
        readme_path = package_dir / "README.md"
        if readme_path.exists():
            readme = readme_path.read_text(encoding="utf-8")
            updated = re.sub(
                r"(course package v)\d+\.\d+\.\d+",
                rf"\g<1>{current_version}",
                readme,
                flags=re.IGNORECASE,
            )
            if updated != readme:
                readme_path.write_text(updated, encoding="utf-8")

    # Validate in-memory definitions as well as saved files when applying.
    check_manifest = {key: value for key, value in manifest.items() if key != "_package_dir"}
    check_manifest["_package_dir"] = package_dir.name
    if apply:
        for lesson_ref in lesson_refs:
            lesson = json.loads((package_dir / lesson_ref["file"]).read_text(encoding="utf-8"))
            validate_lesson(check_manifest, lesson, lesson["lesson_id"])
    return package_count, manifest["package_version"]

def run(apply: bool) -> int:
    package_dirs = sorted(
        path for path in SOURCE_ROOT.iterdir()
        if path.is_dir() and (path / "manifest.json").is_file()
    )
    if not package_dirs:
        raise ValueError(f"No course package sources found under {SOURCE_ROOT}")
    seen: set[str] = set()
    total = 0
    for package_dir in package_dirs:
        count, version = process_package(package_dir, apply)
        seen.update(
            lesson["id"]
            for module in json.loads((package_dir / "manifest.json").read_text(encoding="utf-8")).get("modules", [])
            for lesson in module.get("lessons", [])
        )
        total += count

    missing = set(CHECKS) - seen
    if missing:
        raise ValueError(f"Authored micro-check registry contains lessons absent from manifests: {sorted(missing)}")
    if total != len(CHECKS):
        raise ValueError(f"Expected {len(CHECKS)} lesson checks; processed {total}")

    if not apply:
        # Full cross-file consistency check, with no writes.
        for package_dir in package_dirs:
            manifest = json.loads((package_dir / "manifest.json").read_text(encoding="utf-8"))
            manifest["_package_dir"] = package_dir.name
            if "true_false" not in manifest.get("compatibility", {}).get("required_block_types", []):
                raise ValueError(f"{package_dir.name}: true_false missing from required_block_types")
            readme_path = package_dir / "README.md"
            if readme_path.exists():
                version_match = re.search(r"course package v(\d+\.\d+\.\d+)", readme_path.read_text(encoding="utf-8"), re.I)
                if version_match and version_match.group(1) != manifest["package_version"]:
                    raise ValueError(f"{package_dir.name}: README and manifest package versions differ")
            for lesson_ref in [item for module in manifest.get("modules", []) for item in module.get("lessons", [])]:
                lesson = json.loads((package_dir / lesson_ref["file"]).read_text(encoding="utf-8"))
                validate_lesson(manifest, lesson, lesson["lesson_id"])

    action = "APPLIED" if apply else "CHECKED"
    print(f"{action}: {total} spaced, protected true/false checkpoints across {len(package_dirs)} packages.")
    for package_dir in package_dirs:
        manifest = json.loads((package_dir / "manifest.json").read_text(encoding="utf-8"))
        print(f"  {manifest['course']['slug']}: v{manifest['package_version']}")
    return 0

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--apply", action="store_true", help="Insert checks, protected keys and version increments.")
    modes.add_argument("--check", action="store_true", help="Validate all 40 checks without writing files.")
    args = parser.parse_args()
    return run(apply=args.apply)

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Interactive checkpoint update failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
