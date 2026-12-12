from __future__ import annotations
import hashlib, io, json, re, zipfile
from pathlib import PurePosixPath
from typing import Any
from fastapi import HTTPException
from jsonschema import Draft202012Validator

SUPPORTED_BLOCKS = {
    'rich_text','heading','callout','worked_example','diagram','code_sample','accordion','tabs',
    'single_choice','multi_select','true_false','matching','ordering',
    'bpmn_lab','sql_lab','practice_submission','glossary','recap'
}
PACKAGE_SCHEMA = {
    'type':'object','required':['schema_version','package_id','package_version','course','compatibility','modules','assets'],
    'properties':{
        'schema_version':{'const':'1.0'},'package_id':{'type':'string','minLength':3},'package_version':{'type':'string','pattern':r'^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(-[0-9A-Za-z.-]+)?$'},
        'course':{'type':'object','required':['id','slug','title','summary','level','estimated_minutes','learning_outcomes'],'properties':{'id':{'type':'string'},'slug':{'type':'string','pattern':r'^[a-z0-9]+(?:-[a-z0-9]+)*$'},'title':{'type':'string','minLength':3},'summary':{'type':'string','minLength':20},'level':{'enum':['foundation','intermediate','advanced','mixed']},'estimated_minutes':{'type':'integer','minimum':10,'maximum':2000},'learning_outcomes':{'type':'array','minItems':1,'items':{'type':'string','minLength':8}}}},
        'compatibility':{'type':'object','required':['min_learning_engine_version','required_block_types'],'properties':{'min_learning_engine_version':{'type':'string'},'required_block_types':{'type':'array','items':{'type':'string'}}}},
        'modules':{'type':'array','minItems':1,'items':{'type':'object','required':['id','title','order','lessons'],'properties':{'id':{'type':'string'},'title':{'type':'string'},'order':{'type':'integer'},'lessons':{'type':'array','minItems':1,'items':{'type':'object','required':['id','file','order','estimated_minutes'],'properties':{'id':{'type':'string'},'file':{'type':'string'},'order':{'type':'integer'},'estimated_minutes':{'type':'integer','minimum':5,'maximum':180}}}}}}},
        'assets':{'type':'array'},'private_resources':{'type':'array'},
        'final_assessment':{'type':'object','required':['assessment_ref','title','question_count','pass_threshold','questions'],'properties':{'assessment_ref':{'type':'string'},'title':{'type':'string'},'question_count':{'type':'integer','minimum':1},'pass_threshold':{'type':'integer','minimum':1,'maximum':100},'questions':{'type':'array','minItems':1,'items':{'type':'object','required':['id','prompt','options'],'properties':{'id':{'type':'string'},'prompt':{'type':'string'},'options':{'type':'array','minItems':2,'items':{'type':'object','required':['id','text'],'properties':{'id':{'type':'string'},'text':{'type':'string'}}}}}}}}}
    }, 'additionalProperties':True
}
LESSON_SCHEMA = {
    'type':'object','required':['schema_version','lesson_id','title','sequence','estimated_minutes','learning_outcomes','blocks'],
    'properties':{'schema_version':{'const':'1.0'},'lesson_id':{'type':'string'},'title':{'type':'string','minLength':3},'sequence':{'type':'integer','minimum':1},'estimated_minutes':{'type':'integer','minimum':5,'maximum':180},'learning_outcomes':{'type':'array','minItems':1},'blocks':{'type':'array','minItems':2,'items':{'type':'object','required':['id','type','type_version','payload'],'properties':{'id':{'type':'string'},'type':{'type':'string'},'type_version':{'type':'string'},'payload':{'type':'object'},'assessment_ref':{'type':['string','null']},'rubric_ref':{'type':['string','null']},'grader_ref':{'type':['string','null']}}}}}
}

def _safe_name(name: str) -> str:
    if '\\' in name or name.startswith('/'):
        raise ValueError(f'Недопустимый путь в архиве: {name}')
    p=PurePosixPath(name)
    if p.is_absolute() or any(part in ('..','') for part in p.parts):
        raise ValueError(f'Недопустимый путь в архиве: {name}')
    return str(p)

def validate_course_package(raw: bytes, max_bytes: int = 15*1024*1024) -> dict[str,Any]:
    if len(raw)>max_bytes:
        raise HTTPException(413,'Архив курса превышает допустимый размер 15 МБ.')
    try:
        zf=zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise HTTPException(400,'Файл не является корректным ZIP-архивом.') from exc
    infos=zf.infolist()
    if len(infos)>500:
        raise HTTPException(400,'Слишком много файлов в пакете курса.')
    names=[]
    total=0
    for info in infos:
        try: safe=_safe_name(info.filename)
        except ValueError as exc: raise HTTPException(400,str(exc)) from exc
        if info.is_dir(): continue
        if safe in names: raise HTTPException(400,f'Повторяющийся файл: {safe}')
        names.append(safe)
        total+=info.file_size
        if info.file_size>8*1024*1024 or total>35*1024*1024:
            raise HTTPException(413,'Распакованный пакет курса слишком велик.')
        if info.compress_size and info.file_size/info.compress_size>120:
            raise HTTPException(400,'Архив имеет подозрительно высокий коэффициент сжатия.')
    file_map={n:zf.read(n) for n in names}
    if 'manifest.json' not in file_map:
        raise HTTPException(400,'В пакете отсутствует manifest.json.')
    try: manifest=json.loads(file_map['manifest.json'].decode('utf-8'))
    except Exception as exc: raise HTTPException(400,'manifest.json содержит некорректный JSON.') from exc
    errors=list(Draft202012Validator(PACKAGE_SCHEMA).iter_errors(manifest))
    if errors: raise HTTPException(422,'Ошибка manifest.json: '+ '; '.join(f'{e.json_path}: {e.message}' for e in errors[:6]))
    lessons=[]
    total_estimated_minutes=0
    all_blocks=set()
    referenced_private={}
    for module in manifest['modules']:
        for item in module['lessons']:
            path=_safe_name(item['file'])
            if path not in file_map: raise HTTPException(422,f"Файл урока не найден: {path}")
            try: lesson=json.loads(file_map[path].decode('utf-8'))
            except Exception as exc: raise HTTPException(422,f"Некорректный JSON урока: {path}") from exc
            errors=list(Draft202012Validator(LESSON_SCHEMA).iter_errors(lesson))
            if errors: raise HTTPException(422,f"Ошибка {path}: "+ '; '.join(f'{e.json_path}: {e.message}' for e in errors[:5]))
            if lesson['lesson_id']!=item['id']:
                raise HTTPException(422,f"lesson_id не совпадает с manifest для {path}")
            if lesson['estimated_minutes'] != item['estimated_minutes']:
                raise HTTPException(422,f"estimated_minutes в manifest не совпадает с уроком {path}")
            total_estimated_minutes += lesson['estimated_minutes']
            seen=set()
            for block in lesson['blocks']:
                if block['type'] not in SUPPORTED_BLOCKS:
                    raise HTTPException(422,f"Неподдерживаемый тип блока {block['type']} в {path}")
                if block['id'] in seen: raise HTTPException(422,f"Повторяющийся block id {block['id']} в {path}")
                seen.add(block['id']); all_blocks.add(block['type'])
                for ref_key in ('assessment_ref','grader_ref'):
                    ref=block.get(ref_key)
                    if ref: referenced_private[ref]=ref_key
            lessons.append({'module_id':module['id'],'module_title':module['title'],'module_order':module['order'],'lesson':lesson})
    if manifest['course']['estimated_minutes'] != total_estimated_minutes:
        raise HTTPException(422,'course.estimated_minutes должен совпадать с суммой длительностей всех уроков.')
    for required in manifest['compatibility']['required_block_types']:
        if required not in SUPPORTED_BLOCKS:
            raise HTTPException(422,f'Курс требует неизвестный тип блока: {required}')
        if required not in all_blocks:
            raise HTTPException(422,f'В manifest заявлен неиспользуемый required block type: {required}')
    private_payloads=[]
    for resource in manifest.get('private_resources',[]):
        path=_safe_name(resource['path'])
        if not path.startswith('private/') or path not in file_map:
            raise HTTPException(422,f"Защищённый ресурс не найден: {path}")
        try: payload=json.loads(file_map[path].decode('utf-8'))
        except Exception as exc: raise HTTPException(422,f"Некорректный private resource: {path}") from exc
        private_payloads.append({'id':resource['id'],'kind':resource['kind'],'data':payload})
    # Ensure all refs in visible blocks and the final exam have a protected payload.
    private_by_id={p['id']:p for p in private_payloads}
    private_ids=set(private_by_id)
    for ref in referenced_private:
        if ref not in private_ids: raise HTTPException(422,f'Не найден защищённый ресурс по ссылке {ref}')

    # Validate interactive block payloads and private grading keys before publication.
    assessment_types={'single_choice','true_false','multi_select','matching','ordering'}
    asset_ids={a.get('id') for a in manifest.get('assets',[])}
    for lesson_record in lessons:
        lesson=lesson_record['lesson']
        for block in lesson['blocks']:
            kind=block['type']
            payload=block.get('payload',{})
            if kind in assessment_types:
                ref=block.get('assessment_ref')
                protected=private_by_id.get(ref or '')
                if not protected or protected.get('kind')!='assessment':
                    raise HTTPException(422,f"Checkpoint {block['id']} должен ссылаться на защищённый assessment resource.")
                key=protected['data']
                options=payload.get('options',[])
                option_ids=[str(x.get('id')) for x in options if x.get('id') is not None]
                if key.get('kind') != kind:
                    raise HTTPException(422,f"Тип protected assessment не совпадает с checkpoint {block['id']}.")
                if kind in {'single_choice','true_false'}:
                    correct=str(key.get('correct_option_id',''))
                    if not option_ids or len(option_ids)!=len(set(option_ids)) or correct not in option_ids:
                        raise HTTPException(422,f"Некорректные варианты или ключ ответа у checkpoint {block['id']}.")
                elif kind=='multi_select':
                    correct={str(x) for x in key.get('correct_option_ids',[])}
                    if not option_ids or len(option_ids)!=len(set(option_ids)) or not correct or not correct.issubset(set(option_ids)):
                        raise HTTPException(422,f"Некорректный multi-select key у checkpoint {block['id']}.")
                elif kind=='matching':
                    left=[str(x.get('id')) for x in payload.get('pairs',[]) if x.get('id')]
                    right=[str(x.get('id')) for x in payload.get('right_options',[]) if x.get('id')]
                    mapping={str(k):str(v) for k,v in key.get('correct_pairs',{}).items()}
                    if not left or not right or len(left)!=len(set(left)) or len(right)!=len(set(right)) or set(mapping)!=set(left) or not set(mapping.values()).issubset(set(right)) or len(set(mapping.values()))!=len(mapping):
                        raise HTTPException(422,f"Некорректные пары или ключ matching у checkpoint {block['id']}.")
                elif kind=='ordering':
                    item_ids=[str(x.get('id')) for x in payload.get('items',[]) if x.get('id')]
                    expected=[str(x) for x in key.get('correct_order_ids',[])]
                    if len(item_ids)<2 or len(item_ids)!=len(set(item_ids)) or len(expected)!=len(item_ids) or set(expected)!=set(item_ids):
                        raise HTTPException(422,f"Некорректный список элементов или ключ ordering у checkpoint {block['id']}.")
            if kind=='practice_submission':
                solution_ref=block.get('solution_ref') or f"{lesson['lesson_id']}-model-solution"
                solution=private_by_id.get(solution_ref)
                if not solution or solution.get('kind')!='model_solution':
                    raise HTTPException(422,f"Для практического блока {block['id']} отсутствует защищённый model solution.")
            if kind=='sql_lab':
                dataset_id=payload.get('dataset_id')
                if not dataset_id or dataset_id not in asset_ids:
                    raise HTTPException(422,f"Для SQL Lab {block['id']} не найден dataset asset.")
                grader=private_by_id.get(block.get('grader_ref') or '')
                if not grader or grader.get('kind')!='grader' or grader['data'].get('kind')!='sql_result' or 'expected_rows' not in grader['data']:
                    raise HTTPException(422,f"Для SQL Lab {block['id']} отсутствует корректный protected grader.")
            if kind=='bpmn_lab' and block.get('grader_ref'):
                grader=private_by_id.get(block['grader_ref'])
                if not grader or grader.get('kind')!='grader' or grader['data'].get('kind')!='bpmn_validator':
                    raise HTTPException(422,f"Для BPMN Lab {block['id']} не найден protected grader.")

    exam=manifest.get('final_assessment')
    if exam:
        if exam.get('assessment_ref') not in private_ids: raise HTTPException(422,'Не найден защищённый final assessment.')
        if exam.get('question_count')!=len(exam.get('questions',[])): raise HTTPException(422,'question_count не совпадает с фактическим количеством вопросов.')
        private_exam_resource=private_by_id[exam['assessment_ref']]
        private_exam=private_exam_resource['data']
        if private_exam_resource.get('kind')!='assessment' or private_exam.get('kind')!='final_exam':
            raise HTTPException(422,'Защищённый ресурс экзамена имеет неверный тип.')
        private_question_ids={q['id'] for q in private_exam.get('questions',[])}
        public_question_ids={q['id'] for q in exam['questions']}
        if not private_question_ids or private_question_ids!=public_question_ids:
            raise HTTPException(422,'Публичные вопросы экзамена не совпадают с защищённым ключом.')
        for question in exam['questions']:
            public_options={str(o['id']) for o in question['options']}
            private_question=next(q for q in private_exam['questions'] if q['id']==question['id'])
            if str(private_question.get('correct_option_id','')) not in public_options:
                raise HTTPException(422,f"Некорректный ключ экзамена для вопроса {question['id']}.")
    assets=[]
    for asset in manifest.get('assets',[]):
        path=_safe_name(asset['path'])
        if path not in file_map: raise HTTPException(422,f"Файл asset не найден: {path}")
        actual=hashlib.sha256(file_map[path]).hexdigest()
        if asset.get('sha256') and asset['sha256'].lower()!=actual:
            raise HTTPException(422,f"SHA-256 не совпадает для asset {path}")
        assets.append({'id':asset['id'],'media_type':asset['media_type'],'content':file_map[path], 'sha256':actual})
    public_manifest={k:v for k,v in manifest.items() if k!='private_resources'}
    return {'manifest':manifest,'public_manifest':public_manifest,'lessons':lessons,'private_payloads':private_payloads,'assets':assets,'checksum':hashlib.sha256(raw).hexdigest()}
