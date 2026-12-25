import {useCallback,useEffect,useMemo,useState} from 'react';
import {createClient,Session,SupabaseClient} from '@supabase/supabase-js';
import {Activity,ArrowLeft,ArrowRight,BookOpen,Box,Brain,Check,ChevronDown,ChevronRight,Cloud,Code2,Compass,Database,FileText,FolderOpen,GraduationCap,HelpCircle,Home,Layers,Lock,LogOut,Menu,PanelLeft,Plus,Search,Settings,ShieldCheck,Sparkles,Target,User,Users,Workflow,Zap} from 'lucide-react';
import {createApi,ApiClient} from './lib/api';
import {Bootstrap,CourseCard,CourseDetail,Lesson} from './lib/types';
import AuthPanel from './components/AuthPanel';
import CoursePlayer from './components/CoursePlayer';
import AdminPanel from './components/AdminPanel';

const COURSE_COLORS=['violet','blue','mint','orange','pink','indigo','teal','rose'];
const COURSE_ICONS=[Workflow,FileText,Layers,Database,Code2,Target,FolderOpen,GraduationCap];

type Page='dashboard'|'courses'|'course'|'lesson'|'admin';

export default function App(){
  const [config,setConfig]=useState<{supabase_url:string;supabase_publishable_key:string;configured:boolean}|null>(null);
  const [supabase,setSupabase]=useState<SupabaseClient|null>(null);
  const [session,setSession]=useState<Session|null>(null);
  const [bootstrap,setBootstrap]=useState<Bootstrap|null>(null);
  const [bootError,setBootError]=useState('');
  const [loading,setLoading]=useState(true);
  const [page,setPage]=useState<Page>('dashboard');
  const [courses,setCourses]=useState<CourseCard[]>([]);
  const [course,setCourse]=useState<CourseDetail|null>(null);
  const [activeLesson,setActiveLesson]=useState<string|null>(null);
  const [sidebarOpen,setSidebarOpen]=useState(true);
  const [toast,setToast]=useState('');
  const [search,setSearch]=useState('');
  const [courseLoading,setCourseLoading]=useState(false);
  const authCallback = window.location.pathname === '/auth/callback' || window.location.search.includes('code=') || window.location.search.includes('type=invite') || window.location.search.includes('type=recovery') || window.location.hash.includes('type=invite') || window.location.hash.includes('type=recovery');

  useEffect(()=>{
    let alive=true;
    let unsubscribe:(()=>void)|undefined;
    (async()=>{
      try{
        const response=await fetch('/api/config',{cache:'no-store'});
        if(!response.ok)throw new Error('Не удалось получить конфигурацию приложения.');
        const value=await response.json();
        if(!alive)return;
        setConfig(value);
        if(value.configured && value.supabase_url && value.supabase_publishable_key){
          const client=createClient(value.supabase_url,value.supabase_publishable_key,{auth:{persistSession:true,autoRefreshToken:true,detectSessionInUrl:true,flowType:'pkce'}});
          setSupabase(client);
          const {data:{subscription}}=client.auth.onAuthStateChange((_event,next)=>setSession(next));
          unsubscribe=()=>subscription.unsubscribe();
          const {data,error}=await client.auth.getSession();
          if(error)throw error;
          if(alive)setSession(data.session);
        }
      }catch(error){
        if(alive){setConfig({supabase_url:'',supabase_publishable_key:'',configured:false});setBootError((error as Error).message);}
      }finally{if(alive)setLoading(false);}
    })();
    return ()=>{alive=false;unsubscribe?.();};
  },[]);

  const api=useMemo<ApiClient|null>(()=>session?.access_token?createApi(session.access_token):null,[session?.access_token]);

  const refreshCourses=useCallback(async()=>{
    if(!api)return;
    const data=await api.request<CourseCard[]>('/api/courses');
    setCourses(data);
  },[api]);

  useEffect(()=>{
    let alive=true;
    if(!api || authCallback){setBootstrap(null);setCourses([]);return;}
    setLoading(true);setBootError('');
    api.request<Bootstrap>('/api/bootstrap',{method:'POST'}).then(async data=>{
      if(!alive)return;setBootstrap(data);await refreshCourses();
    }).catch(err=>{if(alive)setBootError(err.message||'Не удалось открыть рабочее пространство.');})
      .finally(()=>{if(alive)setLoading(false);});
    return ()=>{alive=false;};
  },[api,refreshCourses,authCallback]);

  useEffect(()=>{
    if(!toast)return;const id=window.setTimeout(()=>setToast(''),3200);return ()=>window.clearTimeout(id);
  },[toast]);

  const openCourse=async(slug:string)=>{
    if(!api)return;setCourseLoading(true);setActiveLesson(null);
    try{const data=await api.request<CourseDetail>(`/api/courses/${slug}`);setCourse(data);setPage('course');}
    catch(e){setToast((e as Error).message);}
    finally{setCourseLoading(false);}
  };
  const continueCourse=async(slug:string)=>{
    if(!api)return;setCourseLoading(true);
    try{
      const data=await api.request<CourseDetail>(`/api/courses/${slug}`);
      setCourse(data);
      const next=data.modules.flatMap(module=>module.lessons).find(lesson=>lesson.is_unlocked&&lesson.status!=='completed');
      if(next){setActiveLesson(next.lesson_key);setPage('lesson');}
      else{setActiveLesson(null);setPage('course');}
    }catch(e){setToast((e as Error).message);}
    finally{setCourseLoading(false);}
  };
  const openLesson=(lessonKey:string)=>{setActiveLesson(lessonKey);setPage('lesson');};
  const refreshCourse=async()=>{if(course)await openCourse(course.course.slug);};
  const signOut=async()=>{await supabase?.auth.signOut();setBootstrap(null);setCourse(null);setPage('dashboard');};

  if(loading && !session)return <LoadingScreen/>;
  if(!config?.configured)return <ConfigurationScreen/>;
  if(authCallback)return <AuthPanel supabase={supabase} invitationMode/>;
  if(!session || !supabase)return <AuthPanel supabase={supabase}/>;
  if(loading)return <LoadingScreen label="Подготавливаем твою академию…"/>;
  if(bootError)return <AccessScreen message={bootError} onSignOut={signOut}/>;
  if(!bootstrap || !api)return <LoadingScreen/>;

  const isOwner=['owner','organization_admin'].includes(bootstrap.membership.role);
  const allLessons=course?.modules.flatMap(m=>m.lessons)||[];
  const activeIndex=allLessons.findIndex(l=>l.lesson_key===activeLesson);
  const candidateNext=activeIndex>=0?allLessons[activeIndex+1]:null;
  const nextLesson=candidateNext?.is_unlocked?candidateNext:null;
  const previousLesson=activeIndex>0?allLessons[activeIndex-1]:null;

  return <div className={`app-shell ${sidebarOpen?'sidebar-expanded':'sidebar-collapsed'}`}>
    <aside className="sidebar">
      <div className="brand-row"><div className="brand-mark"><GraduationCap size={22}/></div>{sidebarOpen&&<div className="brand-copy"><strong>CareerOS</strong><span>ACADEMY</span></div>}</div>
      <button className="workspace-switch"><div className="workspace-avatar">{(bootstrap.organizations[0]?.name||'C').slice(0,1)}</div>{sidebarOpen&&<><span><b>{bootstrap.organizations[0]?.name||'CareerOS'}</b><small>Personal workspace</small></span><ChevronDown size={16}/></>}</button>
      <nav className="nav-group">
        <p className="nav-caption">{sidebarOpen?'WORKSPACE':''}</p>
        <NavButton active={page==='dashboard'} icon={<Home size={18}/>} label="Обзор" expanded={sidebarOpen} onClick={()=>setPage('dashboard')}/>
        <NavButton active={page==='courses'||page==='course'||page==='lesson'} icon={<BookOpen size={18}/>} label="Мои курсы" expanded={sidebarOpen} onClick={()=>setPage('courses')}/>
        <NavButton active={page==='admin'} icon={<Users size={18}/>} label="Управление" expanded={sidebarOpen} onClick={()=>setPage('admin')} hidden={!isOwner}/>
      </nav>
      <div className="sidebar-spacer"/>
      <div className="sidebar-bottom">
        <div className="sidebar-support"><div className="support-icon"><HelpCircle size={17}/></div>{sidebarOpen&&<span><b>Нужна помощь?</b><small>Learning support</small></span>}</div>
        <button className="profile-menu" onClick={signOut}><div className="profile-avatar">{(session.user.email||'U').slice(0,1).toUpperCase()}</div>{sidebarOpen&&<><span><b>{session.user.email}</b><small>{isOwner?'Owner':'Student'}</small></span><LogOut size={16}/></>}</button>
      </div>
      <button className="sidebar-toggle" onClick={()=>setSidebarOpen(x=>!x)} aria-label="Toggle navigation"><PanelLeft size={17}/></button>
    </aside>

    <main className="main-area">
      <header className="topbar">
        <div className="breadcrumb"><span>CareerOS Academy</span><ChevronRight size={14}/><b>{page==='dashboard'?'Обзор':page==='courses'?'Мои курсы':page==='admin'?'Управление':page==='lesson'?'Учебная аудитория':'Курс'}</b></div>
        <div className="topbar-actions"><div className="search-box"><Search size={16}/><input value={search} onChange={e=>setSearch(e.target.value)} onKeyDown={e=>{if(e.key==='Enter')setPage('courses');}} placeholder="Поиск курсов · Enter" aria-label="Поиск курсов" /></div><button className="icon-button" title="Обновить курсы" onClick={()=>refreshCourses().catch(e=>setToast(e.message))}><Activity size={18}/></button><div className="topbar-avatar">{(session.user.email||'U').slice(0,1).toUpperCase()}</div></div>
      </header>
      <div className="page-content">
        {page==='dashboard'&&<Dashboard api={api} courses={courses} bootstrap={bootstrap} openCourse={openCourse} continueCourse={continueCourse} goCourses={()=>setPage('courses')}/>}
        {page==='courses'&&<CoursesPage courses={courses.filter(c=>(c.title+' '+c.summary).toLowerCase().includes(search.toLowerCase()))} openCourse={openCourse} loading={courseLoading}/>}
        {page==='course'&&course&&<CoursePage course={course} onBack={()=>setPage('courses')} openLesson={openLesson} onRefresh={refreshCourse} api={api}/>}
        {page==='lesson'&&course&&activeLesson&&<CoursePlayer api={api} course={course} lessonKey={activeLesson} onBack={()=>setPage('course')} onNext={nextLesson?()=>openLesson(nextLesson.lesson_key):undefined} onPrevious={previousLesson?()=>openLesson(previousLesson.lesson_key):undefined} onToast={setToast} onComplete={refreshCourse}/>}
        {page==='admin'&&isOwner&&<AdminPanel api={api} onToast={setToast} onCoursesChanged={refreshCourses}/>}
        {(page==='course'||page==='lesson')&&!course&&<div className="empty-state"><BookOpen size={34}/><h2>Выбери курс</h2><button className="primary-button" onClick={()=>setPage('courses')}>Открыть каталог</button></div>}
      </div>
      <footer className="app-footer"><span>CareerOS Academy · Learning by doing</span><span><Cloud size={13}/> Cloud workspace</span></footer>
    </main>
    {toast&&<div className="toast"><Check size={16}/>{toast}</div>}
  </div>;
}

function NavButton({active,icon,label,expanded,onClick,hidden=false}:{active:boolean;icon:React.ReactNode;label:string;expanded:boolean;onClick:()=>void;hidden?:boolean}){
  if(hidden)return null;
  return <button className={`nav-item ${active?'active':''}`} onClick={onClick}><span>{icon}</span>{expanded&&<b>{label}</b>}{expanded&&active&&<i/>}</button>;
}

function Dashboard({api,courses,bootstrap,openCourse,continueCourse,goCourses}:{api:ApiClient;courses:CourseCard[];bootstrap:Bootstrap;openCourse:(slug:string)=>void;continueCourse:(slug:string)=>void;goCourses:()=>void}){
  const [summary,setSummary]=useState<any>(null);
  useEffect(()=>{api.request('/api/progress/summary').then(setSummary).catch(()=>setSummary(null));},[api,courses]);
  const current=courses.find(c=>c.progress_percent>0&&c.progress_percent<100)||courses.find(c=>c.progress_percent<100);
  return <>
    <section className="welcome-hero">
      <div className="hero-copy"><span className="eyebrow"><Sparkles size={14}/> YOUR LEARNING SPACE</span><h1>Привет, {bootstrap.user.display_name?.split(' ')[0]||bootstrap.user.email.split('@')[0]}!</h1><p>Продолжай развивать аналитическое мышление. Сегодня — ещё один шаг к сильной профессиональной экспертизе.</p><div className="hero-actions"><button className="primary-button" onClick={()=>current?continueCourse(current.slug):goCourses()}>{current?'Продолжить обучение':'Выбрать курс'} <ArrowRight size={17}/></button><button className="text-button" onClick={goCourses}>Все курсы</button></div></div>
      <div className="hero-illustration"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="hero-globe"><GraduationCap size={54}/></div><div className="floating-card float-card-one"><Check size={14}/> <span>Learning progress</span></div><div className="floating-card float-card-two"><Zap size={16}/><b>{summary?.xp||0} XP</b></div></div>
    </section>
    <section className="stat-grid">
      <StatCard icon={<BookOpen/>} label="Курсов доступно" value={courses.length} note="Твоя учебная библиотека" tone="purple"/>
      <StatCard icon={<Check/>} label="Уроков пройдено" value={`${summary?.completed_lessons||0}/${summary?.total_lessons||0}`} note="Подтверждённое обучение" tone="green"/>
      <StatCard icon={<Target/>} label="Общий прогресс" value={`${summary?.progress_percent||0}%`} note="По всем курсам" tone="blue"/>
      <StatCard icon={<Zap/>} label="Опыт" value={summary?.xp||0} note="За учебные достижения" tone="orange"/>
    </section>
    <section className="section-heading"><div><span className="eyebrow">YOUR PROGRAM</span><h2>{current?'Продолжить обучение':'Ты прошёл доступные курсы'}</h2><p>{current?'Вернись к следующему незавершённому уроку или выбери новое направление.':'Посмотри каталог и выбери следующую программу.'}</p></div><button className="text-button" onClick={goCourses}>Каталог курсов <ArrowRight size={16}/></button></section>
    {current&&<div className="continue-card"><div className="continue-art"><div className="art-circle"><GraduationCap size={40}/></div><span>CAREEROS ACADEMY</span></div><div className="continue-info"><div className="inline-meta"><span className="course-level">{current.level}</span><span>{current.lesson_count} уроков</span><span>{Math.round(current.estimated_minutes/60)} ч обучения</span></div><h3>{current.title}</h3><p>{current.summary}</p><div className="progress-meta"><span>Твой прогресс</span><b>{current.progress_percent}%</b></div><div className="progress-track"><i style={{width:`${current.progress_percent}%`}}/></div><button className="primary-button" onClick={()=>continueCourse(current.slug)}>Продолжить обучение <ArrowRight size={16}/></button></div></div>}
    <section className="section-heading compact"><div><span className="eyebrow">EXPLORE</span><h2>Твоя академия</h2></div></section>
    <div className="course-grid">{courses.slice(0,4).map((c,i)=><CourseCardUI key={c.slug} course={c} color={COURSE_COLORS[i%COURSE_COLORS.length]} Icon={COURSE_ICONS[i%COURSE_ICONS.length]} onClick={()=>openCourse(c.slug)}/>)}</div>
  </>;
}
function StatCard({icon,label,value,note,tone}:{icon:React.ReactNode;label:string;value:any;note:string;tone:string}){return <div className="stat-card"><div className={`stat-icon ${tone}`}>{icon}</div><span>{label}</span><strong>{value}</strong><small>{note}</small></div>}
function CoursesPage({courses,openCourse,loading}:{courses:CourseCard[];openCourse:(slug:string)=>void;loading:boolean}){
  return <><div className="page-heading"><div><span className="eyebrow">LEARNING LIBRARY</span><h1>Мои курсы</h1><p>Практические программы для профессионального развития в Business и System Analysis.</p></div><div className="heading-chip"><Layers size={17}/>{courses.length} программ</div></div>{loading&&<div className="loading-inline">Загружаем курс…</div>}<div className="course-grid large">{courses.map((c,i)=><CourseCardUI key={c.slug} course={c} color={COURSE_COLORS[i%COURSE_COLORS.length]} Icon={COURSE_ICONS[i%COURSE_ICONS.length]} onClick={()=>openCourse(c.slug)}/>)}</div>{!courses.length&&<div className="empty-state"><BookOpen size={34}/><h2>Курсы пока не найдены</h2><p>После импорта учебных пакетов они появятся здесь.</p></div>}</>;
}
function CourseCardUI({course,color,Icon,onClick}:{course:CourseCard;color:string;Icon:any;onClick:()=>void}){
  return <button className="course-card" onClick={onClick}><div className={`course-cover ${color}`}><div className="cover-pattern"/><div className="cover-icon"><Icon size={34}/></div><span>CAREEROS / COURSE</span></div><div className="course-card-body"><div className="course-card-meta"><span className="course-level">{course.level}</span><span>{course.lesson_count} уроков</span></div><h3>{course.title}</h3><p>{course.summary}</p><div className="course-card-progress"><div className="progress-track"><i style={{width:`${course.progress_percent}%`}}/></div><span>{course.progress_percent}%</span></div><div className="course-card-footer"><span>{course.completed_lessons} из {course.lesson_count} уроков</span><span className="circle-arrow"><ArrowRight size={16}/></span></div></div></button>;
}
function CoursePage({course,onBack,openLesson,onRefresh,api}:{course:CourseDetail;onBack:()=>void;openLesson:(key:string)=>void;onRefresh:()=>void;api:ApiClient}){
  const [exam,setExam]=useState<any>(null);const [examOpen,setExamOpen]=useState(false);
  const [xp,setXp]=useState(0);
  useEffect(()=>{api.request('/api/progress/xp').then((r:any)=>setXp(r.total||0)).catch(()=>{});},[api]);
  const percent=Math.round(course.completed_lessons/Math.max(course.lesson_count,1)*100);
  const allLessonsCompleted=course.completed_lessons>=course.lesson_count && course.lesson_count>0;
  return <><button className="back-link" onClick={onBack}><ArrowLeft size={16}/> Все курсы</button><div className="course-hero-detail"><div><span className="eyebrow">COURSE / {course.version.package_version}</span><h1>{course.course.title}</h1><p>{course.course.summary}</p><div className="course-hero-meta"><span><BookOpen size={15}/>{course.lesson_count} уроков</span><span><Zap size={15}/>{xp} XP earned</span><span><Target size={15}/>{course.course.level}</span></div></div><div className="course-progress-ring" style={{'--progress':`${percent*3.6}deg`} as React.CSSProperties}><div><b>{percent}%</b><span>пройдено</span></div></div></div>
    <section className="section-heading compact"><div><span className="eyebrow">COURSE ROADMAP</span><h2>Программа обучения</h2><p>Проходи уроки последовательно. Каждый следующий шаг открывает новую практическую задачу.</p></div></section>
    <div className="module-list">{course.modules.map((m,idx)=><div className="module-card" key={m.id}><div className="module-head"><div className="module-number">{String(idx+1).padStart(2,'0')}</div><div className="module-title"><h3>{m.title}</h3><p>{m.description}</p></div><div className="module-progress-count">{m.lessons.filter(l=>l.status==='completed').length}/{m.lessons.length} <span>уроков</span></div></div><div className="lesson-list">{m.lessons.map((lesson,i)=><button className={`lesson-row ${lesson.is_unlocked?'':'locked'}`} key={lesson.lesson_key} disabled={!lesson.is_unlocked} onClick={()=>openLesson(lesson.lesson_key)}><span className={`lesson-status ${lesson.status}`}>{lesson.is_unlocked?<Check size={14}/>:<Lock size={14}/>}</span><span className="lesson-row-main"><b>{lesson.title}</b><small>{lesson.estimated_minutes} минут · {lesson.status==='completed'?'Завершён':lesson.status==='in_progress'?'В процессе':'Не начат'}</small></span><span className="lesson-row-action"><span>Открыть</span><ChevronRight size={17}/></span></button>)}</div></div>)}</div>
    {course.manifest.final_assessment&&<div className="exam-banner"><div className="exam-icon"><Brain size={28}/></div><div><span className="eyebrow">FINAL CHALLENGE</span><h3>{course.manifest.final_assessment.title}</h3><p>{course.manifest.final_assessment.question_count} вопросов · Проходной порог {course.manifest.final_assessment.pass_threshold}%</p><small>{allLessonsCompleted?'Все обязательные уроки завершены. Экзамен открыт.':`Заверши все уроки, чтобы открыть экзамен · ${course.completed_lessons}/${course.lesson_count}`}</small></div><button className="secondary-button" disabled={!allLessonsCompleted} onClick={async()=>{try{const e=await api.request(`/api/courses/${course.course.slug}/exam`);setExam(e);setExamOpen(true);}catch(e){alert((e as Error).message)}}}>Начать экзамен <ArrowRight size={16}/></button></div>}
    {examOpen&&exam&&<ExamModal exam={exam} slug={course.course.slug} api={api} onClose={()=>setExamOpen(false)} onPassed={onRefresh}/>}
  </>;
}
function LoadingScreen({label='Загружаем CareerOS Academy…'}:{label?:string}){return <div className="full-loading"><div className="loading-logo"><GraduationCap size={32}/></div><b>CareerOS Academy</b><span>{label}</span><div className="loading-bar"><i/></div></div>}
function ConfigurationScreen(){return <div className="full-loading"><div className="loading-logo"><Cloud size={32}/></div><b>CareerOS Academy</b><span>Облачный проект ещё не настроен.</span><p>Добавь Supabase URL, Publishable Key, Secret Key и email владельца в переменные окружения хостинга.</p></div>}
function AccessScreen({message,onSignOut}:{message:string;onSignOut:()=>void}){return <div className="full-loading"><div className="loading-logo"><ShieldCheck size={32}/></div><b>Доступ пока не открыт</b><span>{message}</span><button className="secondary-button" onClick={onSignOut}>Выйти</button></div>}

function ExamModal({exam,slug,api,onClose,onPassed}:{exam:any;slug:string;api:ApiClient;onClose:()=>void;onPassed:()=>void}){
  const [answers,setAnswers]=useState<Record<string,string>>({});const [result,setResult]=useState<any>(null);const [busy,setBusy]=useState(false);
  const submit=async()=>{setBusy(true);try{const r=await api.request(`/api/courses/${slug}/exam/submit`,{method:'POST',body:JSON.stringify({answers})});setResult(r);if(r.passed)onPassed();}catch(e){alert((e as Error).message);}finally{setBusy(false);}};
  return <div className="modal-backdrop"><div className="exam-modal"><div className="modal-head"><div><span className="eyebrow">FINAL ASSESSMENT</span><h2>{exam.title}</h2></div><button className="icon-button" onClick={onClose}>×</button></div>{!result?<><div className="exam-instructions">Выбери по одному варианту для каждого вопроса. Ответы проверяются после отправки всего экзамена.</div>{exam.questions.map((q:any,i:number)=><div className="exam-question" key={q.id}><b>{i+1}. {q.prompt}</b>{q.options.map((o:any)=><button className={`answer-option ${answers[q.id]===o.id?'selected':''}`} key={o.id} onClick={()=>setAnswers(a=>({...a,[q.id]:o.id}))}><span className="radio-dot"/>{o.text}</button>)}</div>)}<button className="primary-button full" disabled={Object.keys(answers).length!==exam.questions.length||busy} onClick={submit}>{busy?'Проверяем…':'Отправить экзамен'}</button></>:<><div className={`exam-result ${result.passed?'passed':'failed'}`}><strong>{result.percent}%</strong><span>{result.passed?'Экзамен пройден':'Пока не пройден'}</span><small>{result.score} из {result.total} правильных ответов</small></div>{result.results.map((r:any,i:number)=><div className="result-row" key={r.question_id}><b>Вопрос {i+1} · {r.correct?'Верно':'Ошибка'}</b><p>{r.explanation}</p></div>)}<button className="primary-button full" onClick={onClose}>Завершить</button></>}</div></div>;
}
