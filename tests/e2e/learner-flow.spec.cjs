const { test, expect } = require('@playwright/test');

const SUPABASE_ORIGIN = 'http://127.0.0.1:54321';
const STUDENT_EMAIL = 'student@example.test';
const VERSION_ID = 'e2e-course-version';

const lessonOneBlocks = [
  { id: 'mission-brief', type: 'callout', type_version: '1.0', payload: { tone: 'note', title: 'Миссия: исследовать проблему', body: 'Сначала выясни, какую задачу нужно решить и как проверить результат.' } },
  { id: 'theory-discovery', type: 'rich_text', type_version: '1.0', payload: { heading: 'Discovery и problem framing', body: '## Начни с контекста\n\nОтделяй наблюдаемые факты от предположений. Сначала определи цель, затем выбирай решение.' } },
  { id: 'tf-check', type: 'true_false', type_version: '1.0', assessment_ref: 'protected-tf-key', payload: { statement: 'Одного интервью достаточно, чтобы подтвердить потребность всей аудитории.', options: [{ id: 'true', text: 'Верно' }, { id: 'false', text: 'Неверно' }] } },
  {
    id: 'match-check', type: 'matching', type_version: '1.0', assessment_ref: 'protected-matching-key',
    payload: {
      title: 'Сопоставь типы требований', prompt: 'Соедини тип требования с его назначением.',
      pairs: [{ id: 'fr', label: 'Functional requirement' }, { id: 'nfr', label: 'Non-functional requirement' }],
      right_options: [
        { id: 'behavior', text: 'Описывает поведение или возможность системы.' },
        { id: 'quality', text: 'Описывает качество, ограничение или условие работы системы.' },
      ],
    },
  },
  {
    id: 'order-check', type: 'ordering', type_version: '1.0', assessment_ref: 'protected-order-key',
    payload: {
      title: 'Расположи шаги discovery', prompt: 'Собери последовательность от постановки проблемы до проверки гипотезы.',
      items: [
        { id: 'analyse', text: 'Исследовать проблему и текущий сценарий.' },
        { id: 'define', text: 'Определить цель и критерий успеха.' },
        { id: 'validate', text: 'Проверить гипотезу на свидетельствах.' },
      ],
    },
  },
  {
    id: 'multi-check', type: 'multi_select', type_version: '1.0', assessment_ref: 'protected-multi-key',
    payload: {
      title: 'Выбери корректные действия',
      prompt: 'Что помогает проверить потребность, а не принять первое предложение за готовое решение?',
      options: [
        { id: 'a', text: 'Сопоставить интервью с наблюдением и доступными данными.' },
        { id: 'b', text: 'Зафиксировать допущения и проверить их.' },
        { id: 'c', text: 'Сразу согласовать предложенную функцию без уточнений.' },
        { id: 'd', text: 'Считать одно мнение универсальным правилом.' },
      ],
      interaction: 'multi_select', feedback_mode: 'after_submit',
    },
  },
  {
    id: 'single-check', type: 'single_choice', type_version: '1.0', assessment_ref: 'protected-single-key',
    payload: {
      prompt: 'Заказчик говорит: «Нам нужен дашборд руководителя». Какой следующий вопрос наиболее полезен?',
      options: [
        { id: '0', text: 'Какой цвет должен быть у графиков?' },
        { id: '1', text: 'Какая технология вам нравится?' },
        { id: '2', text: 'Какое управленческое решение должен поддержать дашборд?' },
        { id: '3', text: 'Можно сразу начать разработку?' },
      ],
      interaction: 'single_select', feedback_mode: 'after_submit',
    },
  },
  {
    id: 'practice-discovery', type: 'practice_submission', type_version: '1.0',
    payload: {
      title: 'Problem Statement + discovery plan',
      task: 'Сформулируй проблему, обозначь целевых пользователей, открытые вопросы и способ проверки гипотезы.',
      steps: ['Опиши проблему через наблюдаемое поведение.', 'Отдели факты от допущений.', 'Подготовь вопросы и источники проверки.'],
      minimum_characters: 30,
      rubric: ['Проблема сформулирована через наблюдаемое поведение.', 'Указаны допущения и способ их проверить.'],
      common_mistakes: ['Подмена проблемы готовой функцией.', 'Выводы по одному неподтверждённому мнению.'],
    },
  },
  {
    id: 'sql-practice', type: 'sql_lab', type_version: '1.0', grader_ref: 'protected-sql-grader',
    payload: {
      title: 'Найди записи учебной выборки',
      prompt: 'Выведи идентификатор и имя всех студентов в порядке возрастания ID.',
      dataset_id: 'e2e-students-dataset',
      starter_sql: 'SELECT id, name FROM students ORDER BY id;',
    },
  },
  {
    id: 'lesson-recap', type: 'recap', type_version: '1.0',
    payload: {
      takeaways: ['Сначала уточняй проблему и критерий успеха.', 'Разделяй факты, гипотезы и решения.', 'Проверяй выводы несколькими источниками.'],
      next_step: 'Переходи к моделированию и проверке решения.',
    },
  },
];

const lessonTwoBlocks = [
  { id: 'bpmn-mission', type: 'callout', type_version: '1.0', payload: { tone: 'note', title: 'Миссия: смоделировать процесс', body: 'Покажи основной путь процесса и проверь, что у него есть логичное начало и завершение.' } },
  {
    id: 'bpmn-editor', type: 'bpmn_lab', type_version: '1.0', grader_ref: 'protected-bpmn-grader',
    payload: { title: 'BPMN: процесс обработки заявки', prompt: 'Открой стартовую модель, проверь структуру и отправь её на автоматическую проверку.', required_elements: ['startEvent', 'task', 'endEvent'] },
  },
  { id: 'bpmn-recap', type: 'recap', type_version: '1.0', payload: { takeaways: ['Pool показывает участника процесса.', 'Sequence Flow задаёт порядок действий.', 'Модель нужно проверять по сценариям.'], next_step: 'Подготовься к итоговой проверке курса.' } },
];

const expectedAnswers = {
  'tf-check': { type: 'true_false', value: 'false' },
  'match-check': { type: 'matching', value: { fr: 'behavior', nfr: 'quality' } },
  'order-check': { type: 'ordering', value: ['define', 'analyse', 'validate'] },
  'multi-check': { type: 'multi_select', value: ['a', 'b'] },
  'single-check': { type: 'single_choice', value: '2' },
};
const exam = {
  title: 'Итоговая проверка',
  questions: [
    { id: 'exam-q1', prompt: 'Что нужно определить до выбора решения?', options: [{ id: 'a', text: 'Цель и критерий успеха' }, { id: 'b', text: 'Цвет интерфейса' }] },
    { id: 'exam-q2', prompt: 'Как надёжнее проверить гипотезу?', options: [{ id: 'a', text: 'Считать первое мнение универсальным' }, { id: 'b', text: 'Сопоставить несколько источников свидетельств' }] },
  ],
};

function makeHarness() {
  const state = {
    completedLessons: new Set(),
    progress: { 'req-discovery': [], 'req-quality': [] },
    attempts: { 'req-discovery': [], 'req-quality': [] },
    practices: {},
    labAttempts: { 'req-discovery': [], 'req-quality': [] },
    notes: {},
    xp: 0,
    xpEvents: new Set(),
    lastLessonPayload: null,
    unknownApiRequests: [],
  };
  const lessonBlocks = { 'req-discovery': lessonOneBlocks, 'req-quality': lessonTwoBlocks };
  const award = (eventKey, points) => {
    if (state.xpEvents.has(eventKey)) return;
    state.xpEvents.add(eventKey);
    state.xp += points;
  };

  const courseDetail = () => {
    const firstDone = state.completedLessons.has('req-discovery');
    return {
      course: { id: 'e2e-course', slug: 'requirements', title: 'Requirements Engineering', summary: 'Практическая программа по работе с требованиями.', level: 'Beginner' },
      version: { id: VERSION_ID, package_version: '1.1.3' },
      manifest: { course: { slug: 'requirements', title: 'Requirements Engineering' }, final_assessment: { title: exam.title, question_count: 2, pass_threshold: 50, assessment_ref: 'protected-final-exam' } },
      modules: [{
        id: 'module-requirements', module_key: 'requirements-foundations', title: 'Requirements foundations',
        description: 'От discovery до проверки аналитического решения.', sort_order: 1,
        lessons: [
          { lesson_key: 'req-discovery', title: 'Discovery и problem framing', sort_order: 1, estimated_minutes: 25, status: state.completedLessons.has('req-discovery') ? 'completed' : 'in_progress', is_unlocked: true },
          { lesson_key: 'req-quality', title: 'Моделирование и проверка решения', sort_order: 2, estimated_minutes: 30, status: state.completedLessons.has('req-quality') ? 'completed' : 'not_started', is_unlocked: firstDone },
        ],
      }],
      lesson_count: 2,
      completed_lessons: state.completedLessons.size,
    };
  };

  const courseCard = () => ({
    id: 'e2e-course', slug: 'requirements', title: 'Requirements Engineering',
    summary: 'Практическая программа по работе с требованиями.', level: 'Beginner',
    course_version_id: VERSION_ID, package_version: '1.1.3', lesson_count: 2,
    completed_lessons: state.completedLessons.size,
    progress_percent: Math.round(state.completedLessons.size / 2 * 100), estimated_minutes: 55,
  });

  const lessonPayload = (lessonKey) => {
    const blocks = lessonBlocks[lessonKey];
    return {
      lesson: {
        lesson_key: lessonKey,
        title: lessonKey === 'req-discovery' ? 'Discovery и problem framing' : 'Моделирование и проверка решения',
        estimated_minutes: lessonKey === 'req-discovery' ? 25 : 30,
        learning_outcomes: lessonKey === 'req-discovery'
          ? ['Формулировать проблему', 'Проверять гипотезы', 'Фиксировать требования']
          : ['Читать BPMN-модель', 'Проверять последовательность процесса'],
        lesson_content: { blocks },
      },
      blocks,
      progress: state.progress[lessonKey].map((block_id) => ({ block_id, status: 'completed' })),
      checkpoint_attempts: state.attempts[lessonKey],
      practices: Object.fromEntries(
        Object.entries(state.practices)
          .filter(([, item]) => item.lesson_key === lessonKey)
          .map(([blockId, item]) => [blockId, item]),
      ),
      lab_attempts: state.labAttempts[lessonKey],
      note: { content: state.notes[lessonKey] || '' },
    };
  };

  async function install(page) {
    await page.route(SUPABASE_ORIGIN + '/**', async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      const corsHeaders = {
        'Access-Control-Allow-Origin': 'http://127.0.0.1:4173',
        'Access-Control-Allow-Headers': 'authorization, apikey, content-type, x-client-info',
        'Access-Control-Allow-Methods': 'GET, POST, PUT, PATCH, DELETE, OPTIONS',
        'Access-Control-Max-Age': '86400',
      };
      if (request.method() === 'OPTIONS') return route.fulfill({ status: 204, headers: corsHeaders });

      if (url.pathname.endsWith('/auth/v1/token')) {
        const now = Math.floor(Date.now() / 1000);
        const session = {
          access_token: 'mock-e2e-access-token', token_type: 'bearer', expires_in: 86_400, expires_at: now + 86_400,
          refresh_token: 'mock-e2e-refresh-token',
          user: {
            id: 'e2e-student-id', aud: 'authenticated', role: 'authenticated', email: STUDENT_EMAIL,
            app_metadata: { provider: 'email', providers: ['email'] },
            user_metadata: { display_name: 'Student Tester' }, identities: [], created_at: new Date().toISOString(),
          },
        };
        return route.fulfill({ status: 200, headers: corsHeaders, contentType: 'application/json', body: JSON.stringify(session) });
      }
      if (url.pathname.endsWith('/auth/v1/user')) {
        return route.fulfill({
          status: 200, headers: corsHeaders, contentType: 'application/json',
          body: JSON.stringify({
            id: 'e2e-student-id', aud: 'authenticated', role: 'authenticated', email: STUDENT_EMAIL,
            app_metadata: { provider: 'email', providers: ['email'] }, user_metadata: { display_name: 'Student Tester' },
            identities: [], created_at: new Date().toISOString(),
          }),
        });
      }
      if (url.pathname.endsWith('/auth/v1/logout')) return route.fulfill({ status: 204, headers: corsHeaders, body: '' });
      return route.fulfill({ status: 404, headers: corsHeaders, contentType: 'application/json', body: JSON.stringify({ message: 'Unexpected Supabase request in E2E mock.' }) });
    });

    await page.route('**/api/**', async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      const path = url.pathname;
      const method = request.method();
      const body = request.postDataJSON?.() || {};
      const respond = (payload, status = 200) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(payload) });

      if (path === '/api/config' && method === 'GET') return respond({ configured: true, supabase_url: SUPABASE_ORIGIN, supabase_publishable_key: 'sb_publishable_e2e_test_key' });
      if (path === '/api/bootstrap' && method === 'POST') {
        return respond({
          user: { id: 'e2e-student-id', email: STUDENT_EMAIL, display_name: 'Student Tester' },
          membership: { organization_id: 'e2e-org', role: 'student', status: 'active' },
          organizations: [{ id: 'e2e-org', slug: 'career-os', name: 'CareerOS Academy', role: 'student' }],
          seeded_courses: 1,
        });
      }
      if (path === '/api/courses' && method === 'GET') return respond([courseCard()]);
      if (path === '/api/progress/summary' && method === 'GET') {
        return respond({ xp: state.xp, completed_lessons: state.completedLessons.size, total_lessons: 2, progress_percent: Math.round(state.completedLessons.size / 2 * 100) });
      }
      if (path === '/api/progress/xp' && method === 'GET') return respond({ total: state.xp });
      if (path === '/api/courses/requirements' && method === 'GET') return respond(courseDetail());

      const lessonMatch = path.match(/^\/api\/courses\/requirements\/lessons\/([^/]+)$/);
      if (lessonMatch && method === 'GET') {
        const lessonKey = lessonMatch[1];
        if (!lessonBlocks[lessonKey]) return respond({ detail: 'Lesson not found' }, 404);
        const payload = lessonPayload(lessonKey);
        state.lastLessonPayload = payload;
        return respond(payload);
      }
      if (path === '/api/notes' && method === 'PUT') {
        state.notes[body.lesson_key] = body.content || '';
        return respond({ saved: true });
      }
      if (path === '/api/progress/block' && method === 'POST') {
        const lessonKey = body.lesson_key;
        const blockId = body.block_id;
        if (!state.progress[lessonKey].includes(blockId)) {
          state.progress[lessonKey].push(blockId);
          award('block:' + lessonKey + ':' + blockId, 2);
        }
        return respond({ block_id: blockId, completed: true });
      }
      if (path === '/api/checkpoints/attempt' && method === 'POST') {
        const lessonKey = body.lesson_key;
        const expected = expectedAnswers[body.block_id];
        if (!expected) return respond({ detail: 'Unknown checkpoint' }, 404);
        let correct = false;
        let correctPayload = {};
        if (expected.type === 'matching') {
          const supplied = body.matching_pairs || {};
          correct = JSON.stringify(Object.fromEntries(Object.entries(supplied).sort())) === JSON.stringify(Object.fromEntries(Object.entries(expected.value).sort()));
          correctPayload = { correct_pairs: expected.value };
        } else if (expected.type === 'ordering') {
          correct = JSON.stringify(body.ordered_item_ids || []) === JSON.stringify(expected.value);
          correctPayload = { correct_order_ids: expected.value };
        } else if (expected.type === 'multi_select') {
          const supplied = [...(body.selected_option_ids || [])].sort();
          correct = JSON.stringify(supplied) === JSON.stringify([...expected.value].sort());
          correctPayload = { correct_option_ids: expected.value };
        } else {
          correct = String(body.selected_option_id) === String(expected.value);
          correctPayload = { correct_option_id: expected.value };
        }
        state.attempts[lessonKey].push({ block_id: body.block_id, correct, created_at: new Date().toISOString() });
        if (correct) {
          award('checkpoint:' + lessonKey + ':' + body.block_id, 5);
          if (!state.progress[lessonKey].includes(body.block_id)) state.progress[lessonKey].push(body.block_id);
        }
        return respond({
          correct,
          explanation: correct ? 'Проверка пройдена. Ответ подтверждён.' : 'Сверь ответ с условием и попробуй ещё раз.',
          xp_awarded: correct ? 5 : 0,
          ...correctPayload,
        });
      }
      if (path === '/api/practice/submissions' && method === 'POST') {
        const lessonKey = body.lesson_key;
        const blockId = body.block_id;
        const status = body.submit ? 'submitted' : 'draft';
        state.practices[blockId] = {
          id: 'submission-' + blockId, block_id: blockId, lesson_key: lessonKey, submission_text: body.content,
          self_review: body.self_review || {}, status, updated_at: new Date().toISOString(),
        };
        if (body.submit) {
          award('practice:' + lessonKey + ':' + blockId, 10);
          if (!state.progress[lessonKey].includes(blockId)) state.progress[lessonKey].push(blockId);
        }
        return respond({ submission_id: 'submission-' + blockId, status, updated_at: new Date().toISOString() });
      }
      const solutionMatch = path.match(/^\/api\/practice\/([^/]+)\/([^/]+)\/([^/]+)\/solution$/);
      if (solutionMatch && method === 'GET') return respond({ model_solution: 'Сильное решение отделяет проблему от функции, фиксирует допущения и описывает проверку гипотезы.' });

      if (path.startsWith('/api/labs/sql/datasets/') && method === 'GET') {
        return respond({ sql: "CREATE TABLE students(id INTEGER PRIMARY KEY, name TEXT); INSERT INTO students VALUES (1, 'Ada'), (2, 'Linus');" });
      }
      if (path === '/api/labs/sql/run' && method === 'POST') {
        const lessonKey = body.lesson_key;
        const blockId = body.block_id;
        state.labAttempts[lessonKey].push({ block_id: blockId, lab_type: 'sql', passed: true });
        award('sql:' + lessonKey + ':' + blockId, 12);
        if (!state.progress[lessonKey].includes(blockId)) state.progress[lessonKey].push(blockId);
        return respond({ passed: true, row_count: 2, columns: ['id', 'name'], rows: [[1, 'Ada'], [2, 'Linus']], feedback: 'Результат соответствует ожидаемой выборке.' });
      }
      if (path === '/api/labs/bpmn/submit' && method === 'POST') {
        const lessonKey = body.lesson_key;
        const blockId = body.block_id;
        const xml = body.xml || '';
        if (!xml.includes('bpmn:definitions') || !xml.includes('startEvent') || !xml.includes('endEvent')) {
          return respond({ detail: 'BPMN-модель не содержит обязательную структуру.' }, 400);
        }
        state.labAttempts[lessonKey].push({ block_id: blockId, lab_type: 'bpmn', passed: true });
        award('bpmn:' + lessonKey + ':' + blockId, 12);
        if (!state.progress[lessonKey].includes(blockId)) state.progress[lessonKey].push(blockId);
        return respond({
          passed: true,
          counts: { startEvent: 1, task: 1, endEvent: 1, sequenceFlow: 2 },
          findings: ['Начальное событие найдено.', 'Задача присутствует.', 'Конечное событие найдено.'],
          note: 'Структурная проверка завершена.',
        });
      }
      if (path === '/api/labs/drafts' && method === 'PUT') return respond({ saved: true });

      if (path === '/api/lessons/complete' && method === 'POST') {
        const lessonKey = body.lesson_key;
        const blocks = lessonBlocks[lessonKey] || [];
        const missing = [];
        for (const block of blocks) {
          if (['rich_text', 'heading', 'callout', 'worked_example', 'diagram', 'code_sample', 'accordion', 'tabs', 'glossary', 'recap'].includes(block.type)) {
            if (!state.progress[lessonKey].includes(block.id)) missing.push(block.id);
          } else if (['single_choice', 'multi_select', 'true_false', 'matching', 'ordering'].includes(block.type)) {
            if (!state.attempts[lessonKey].some((attempt) => attempt.block_id === block.id && attempt.correct)) missing.push(block.id);
          } else if (block.type === 'practice_submission') {
            if (state.practices[block.id]?.status !== 'submitted') missing.push(block.id);
          } else if (['sql_lab', 'bpmn_lab', 'api_mock_lab'].includes(block.type)) {
            if (!state.labAttempts[lessonKey].some((attempt) => attempt.block_id === block.id && attempt.passed)) missing.push(block.id);
          }
        }
        if (missing.length) return respond({ detail: { message: 'Урок ещё не завершён. Выполни обязательные блоки.', missing_block_ids: missing } }, 409);
        if (!state.completedLessons.has(lessonKey)) {
          state.completedLessons.add(lessonKey);
          award('lesson:' + lessonKey, 20);
        }
        return respond({ completed: true, lesson_key: lessonKey, xp: 20 });
      }
      if (path === '/api/courses/requirements/exam' && method === 'GET') {
        if (state.completedLessons.size !== 2) return respond({ detail: 'Не все обязательные уроки завершены.' }, 409);
        return respond(exam);
      }
      if (path === '/api/courses/requirements/exam/submit' && method === 'POST') {
        const answers = body.answers || {};
        const correct = answers['exam-q1'] === 'a' && answers['exam-q2'] === 'b';
        const results = [
          { question_id: 'exam-q1', correct: answers['exam-q1'] === 'a', explanation: 'Сначала определи цель и критерий успеха.' },
          { question_id: 'exam-q2', correct: answers['exam-q2'] === 'b', explanation: 'Гипотезу нужно сопоставлять с несколькими источниками.' },
        ];
        if (correct) award('course-exam', 50);
        return respond({ score: correct ? 2 : 0, total: 2, percent: correct ? 100 : 0, passed: correct, pass_threshold: 50, results });
      }

      state.unknownApiRequests.push(method + ' ' + path);
      return respond({ detail: 'Unhandled E2E API request: ' + method + ' ' + path }, 501);
    });
  }

  return { state, install };
}

async function signInAsStudent(page) {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Войти в академию' })).toBeVisible();
  await page.locator('input[type="email"]').fill(STUDENT_EMAIL);
  await page.locator('input[type="password"]').fill('ExamplePassword123!');
  await page.getByRole('button', { name: /^Войти/ }).click();
  await expect(page.getByRole('heading', { name: /Привет, Student/ })).toBeVisible();
}

async function openRequirementsCourse(page) {
  await page.locator('.sidebar .nav-item').nth(1).click();
  await expect(page.getByRole('heading', { name: 'Мои курсы' })).toBeVisible();
  await page.getByRole('button', { name: /Requirements Engineering/ }).click();
  await expect(page.getByRole('heading', { name: 'Requirements Engineering' })).toBeVisible();
}

test('invited student sees private sign-in and password rules', async ({ page }) => {
  const harness = makeHarness();
  await harness.install(page);
  await page.goto('/auth/callback?type=invite');

  await expect(page.getByRole('heading', { name: 'Создай пароль' })).toBeVisible();
  await page.locator('input[type="password"]').nth(0).fill('short');
  await page.locator('input[type="password"]').nth(1).fill('short');
  await page.getByRole('button', { name: /Сохранить пароль/ }).click();
  await expect(page.getByText('Пароль должен содержать не менее 10 символов.')).toBeVisible();

  await page.locator('input[type="password"]').nth(0).fill('LongEnoughPassword1');
  await page.locator('input[type="password"]').nth(1).fill('DifferentPassword2');
  await page.getByRole('button', { name: /Сохранить пароль/ }).click();
  await expect(page.getByText('Пароли не совпадают.')).toBeVisible();

  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Войти в академию' })).toBeVisible();
  await expect(page.getByText('Публичной регистрации нет. Доступ выдаётся по персональному приглашению.')).toBeVisible();
});

test('student completes interactive lessons, SQL/BPMN labs and final exam', async ({ page }) => {
  const harness = makeHarness();
  await harness.install(page);
  await signInAsStudent(page);
  await openRequirementsCourse(page);

  const firstLessonRow = page.locator('.lesson-row').nth(0);
  const secondLessonRow = page.locator('.lesson-row').nth(1);
  await expect(firstLessonRow).toBeEnabled();
  await expect(secondLessonRow).toBeDisabled();
  await firstLessonRow.click();

  await expect(page.locator('.lesson-title-area h1')).toHaveText('Discovery и problem framing');
  expect(JSON.stringify(harness.state.lastLessonPayload)).not.toMatch(/correct_option_id|correct_option_ids|correct_pairs|correct_order_ids/);

  await page.locator('#block-mission-brief').getByRole('button', { name: /Прочитал/ }).click();
  await page.locator('#block-theory-discovery').getByRole('button', { name: /Отметить как изученное/ }).click();

  const falseTrue = page.locator('#block-tf-check');
  const xpBeforeWrongAnswer = harness.state.xp;
  await falseTrue.getByRole('button', { name: 'Верно', exact: true }).click();
  await falseTrue.getByRole('button', { name: 'Проверить ответ' }).click();
  await expect(falseTrue.getByText(/Пока неверно/)).toBeVisible();
  expect(harness.state.xp).toBe(xpBeforeWrongAnswer);
  await falseTrue.getByRole('button', { name: 'Неверно', exact: true }).click();
  await falseTrue.getByRole('button', { name: 'Проверить ответ' }).click();
  await expect(falseTrue.getByText(/Ответ верный/)).toBeVisible();

  const matching = page.locator('#block-match-check');
  await matching.locator('select').nth(0).selectOption('behavior');
  await matching.locator('select').nth(1).selectOption('quality');
  await matching.getByRole('button', { name: 'Проверить сопоставление' }).click();
  await expect(matching.getByText(/Все пары сопоставлены верно/)).toBeVisible();

  const ordering = page.locator('#block-order-check');
  await ordering.locator('.ordering-row').nth(1).getByRole('button', { name: 'Переместить выше' }).click();
  await ordering.getByRole('button', { name: 'Проверить порядок' }).click();
  await expect(ordering.getByText(/Последовательность верная/)).toBeVisible();

  const multi = page.locator('#block-multi-check');
  await multi.getByRole('button', { name: /Сопоставить интервью с наблюдением/ }).click();
  await multi.getByRole('button', { name: /Зафиксировать допущения/ }).click();
  await multi.getByRole('button', { name: 'Проверить ответ' }).click();
  await expect(multi.getByText(/Ответ верный/)).toBeVisible();

  const single = page.locator('#block-single-check');
  await single.getByRole('button', { name: /Какое управленческое решение/ }).click();
  await single.getByRole('button', { name: 'Проверить ответ' }).click();
  await expect(single.getByText(/Ответ верный/)).toBeVisible();

  const practice = page.locator('#block-practice-discovery');
  await practice.locator('textarea.practice-editor').fill('Проблема: сотрудники не могут быстро найти актуальные правила. Проверю гипотезу через интервью, наблюдение и анализ обращений.');
  await practice.locator('.rubric-check input').nth(0).check({ force: true });
  await practice.locator('.rubric-check input').nth(1).check({ force: true });
  await practice.getByRole('button', { name: /Сохранить черновик/ }).click();
  await expect(practice.locator('.submission-state')).toHaveText('Черновик');
  await practice.getByRole('button', { name: /Отправить работу/ }).click();
  await expect(practice.locator('.submission-state')).toHaveText('Отправлено');
  await practice.getByRole('button', { name: /Показать пример решения/ }).click();
  await expect(practice.getByText(/Сильное решение отделяет проблему/)).toBeVisible();

  const sql = page.locator('#block-sql-practice');
  await sql.getByRole('button', { name: 'Подключить БД' }).click();
  await expect(sql.getByText('Учебная PostgreSQL база готова')).toBeVisible();
  await sql.locator('textarea.sql-editor').fill('SELECT id, name FROM students ORDER BY id;');
  await sql.getByRole('button', { name: /Run query/ }).click();
  await expect(sql.getByText('Expected result')).toBeVisible({ timeout: 20_000 });
  await expect(sql.getByText('Ada')).toBeVisible();

  await page.locator('#block-lesson-recap').getByRole('button', { name: /Закрепил материал/ }).click();
  await page.locator('.notes-panel textarea').fill('Проверить распространённость сценария на нескольких источниках.');
  await page.locator('.notes-panel').getByRole('button', { name: /Сохранить заметки/ }).click();
  await expect(page.locator('.notes-actions')).toContainText('Сохранено в облаке');

  await page.getByRole('button', { name: 'Завершить урок' }).click();
  await expect(page.getByRole('heading', { name: 'Requirements Engineering' })).toBeVisible();
  await expect(page.locator('.lesson-row').nth(0)).toContainText('Завершён');
  await expect(page.locator('.lesson-row').nth(1)).toBeEnabled();
  await expect(page.locator('.exam-banner').getByRole('button', { name: 'Начать экзамен' })).toBeDisabled();

  await page.reload();
  await expect(page.getByRole('heading', { name: /Привет, Student/ })).toBeVisible();
  await openRequirementsCourse(page);
  await page.locator('.lesson-row').nth(0).click();
  await expect(page.locator('.notes-panel textarea')).toHaveValue('Проверить распространённость сценария на нескольких источниках.');
  await page.locator('.lesson-sidebar').getByRole('button', { name: /К программе курса/ }).click();

  await page.locator('.sidebar').getByRole('button', { name: /Обзор/ }).click();
  await page.locator('.welcome-hero').getByRole('button', { name: /Продолжить обучение/ }).click();
  await expect(page.getByRole('heading', { name: 'Моделирование и проверка решения' })).toBeVisible();

  await page.locator('#block-bpmn-mission').getByRole('button', { name: /Прочитал/ }).click();
  const bpmn = page.locator('#block-bpmn-editor');
  await bpmn.locator('.bpmn-canvas svg').first().waitFor({ state: 'visible', timeout: 30_000 });
  await expect(bpmn.getByText('Modeler by bpmn.io')).toBeVisible();
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    bpmn.getByRole('button', { name: /Export XML/ }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/req-quality\.bpmn$/);
  await bpmn.getByRole('button', { name: 'Проверить модель' }).click();
  await expect(bpmn.getByText('Базовая проверка пройдена')).toBeVisible();

  await page.locator('#block-bpmn-recap').getByRole('button', { name: /Закрепил материал/ }).click();
  await page.getByRole('button', { name: 'Завершить урок' }).click();
  await expect(page.getByRole('heading', { name: 'Requirements Engineering' })).toBeVisible();
  await expect(page.locator('.lesson-row').nth(1)).toContainText('Завершён');
  await expect(page.locator('.exam-banner').getByRole('button', { name: 'Начать экзамен' })).toBeEnabled();

  await page.locator('.exam-banner').getByRole('button', { name: 'Начать экзамен' }).click();
  await expect(page.locator('.exam-modal').getByRole('heading', { name: 'Итоговая проверка' })).toBeVisible();
  await page.locator('.exam-question').nth(0).getByRole('button', { name: 'Цель и критерий успеха' }).click();
  await page.locator('.exam-question').nth(1).getByRole('button', { name: 'Сопоставить несколько источников свидетельств' }).click();
  await page.getByRole('button', { name: 'Отправить экзамен' }).click();
  await expect(page.locator('.exam-result')).toContainText('Экзамен пройден');

  expect(harness.state.unknownApiRequests).toEqual([]);
});

test('dashboard, roadmap and lesson view fit desktop, tablet and mobile widths', async ({ page }) => {
  const harness = makeHarness();
  await harness.install(page);
  await signInAsStudent(page);

  const viewports = [
    { width: 1440, height: 1000 },
    { width: 1024, height: 900 },
    { width: 768, height: 900 },
    { width: 390, height: 844 },
  ];
  for (const viewport of viewports) {
    await page.setViewportSize(viewport);
    let dimensions = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }));
    expect(dimensions.scroll, 'dashboard overflows at ' + viewport.width + 'px').toBeLessThanOrEqual(dimensions.client + 2);

    await openRequirementsCourse(page);
    dimensions = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }));
    expect(dimensions.scroll, 'course roadmap overflows at ' + viewport.width + 'px').toBeLessThanOrEqual(dimensions.client + 2);

    await page.locator('.lesson-row').nth(0).click();
    dimensions = await page.evaluate(() => ({
      scroll: document.documentElement.scrollWidth,
      client: document.documentElement.clientWidth,
      offenders: [...document.querySelectorAll('body *')].map((el) => {
        const rect = el.getBoundingClientRect();
        return {
          tag: el.tagName,
          id: el.id,
          className: typeof el.className === 'string' ? el.className : '',
          left: Math.round(rect.left),
          right: Math.round(rect.right),
          width: Math.round(rect.width),
          scrollWidth: el.scrollWidth,
          clientWidth: el.clientWidth,
        };
      }).filter((el) => el.right > window.innerWidth + 1 || el.left < -1 || el.scrollWidth > el.clientWidth + 12)
        .sort((a, b) => b.right - a.right).slice(0, 15),
    }));
    expect(
      dimensions.scroll,
      'lesson player overflows at ' + viewport.width + 'px: ' + JSON.stringify(dimensions.offenders),
    ).toBeLessThanOrEqual(dimensions.client + 2);
    await page.locator('.lesson-sidebar').getByRole('button', { name: /К программе курса/ }).click();
    await page.locator('.sidebar .nav-item').nth(0).click();
  }
  expect(harness.state.unknownApiRequests).toEqual([]);
});
