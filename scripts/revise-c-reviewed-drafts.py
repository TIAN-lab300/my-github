"""Replace flagged C drafts via API, preserving old content and review history."""
import json,os
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1];prefix=os.environ.get('ZHIXING_TEACHING_REVISION_PREFIX','c')
assert prefix.replace('-','').isalnum()
paths={k:root/f'output/{prefix}-{v}-20261208.json' for k,v in {'package':'complete-teaching-drafts','manifest':'teaching-draft-import','reviews':'teaching-review','revision':'draft-revisions'}.items()}
state={k:json.loads(p.read_text(encoding='utf-8')) if p.exists() else {'changes':[],'published':False} for k,p in paths.items()}
package,manifest,reviews,revision=(state[k] for k in ('package','manifest','reviews','revision'))
changes={
'public-C01-K002:practice':('在C17普通函数体中执行完整声明 double x=7/2;，随后立即检查x，其数值是多少？',['3.0','3.5','4.0','2.0'],'7和2都是int字面量，先执行整数除法得到3，再转换为double并初始化x为3.0。浮点目标类型不会追溯改变已执行的整数除法。'),
'public-C01-K003:practice':('C17中已包含<stdio.h>并声明int x;。调用scanf("%d", &x)返回1，能确定以下哪件事？',['一个整数输入项已成功读入并赋给x','读入的整数值恰好是1','标准输入的全部字符已经耗尽','下一次调用scanf也一定成功'],'返回值1表示一个输入项成功读入并赋值；它不表示输入的数值为1，也不保证输入流已经耗尽或未来读取成功。'),
'public-C01-K003:retest':('C17中已包含<stdio.h>，局部数组char buf[16];。假设输入行至少含20个普通字符，要求最多存入15个字符并保留结尾空字符，哪种调用的长度参数正确？',['fgets(buf,16,stdin)','fgets(buf,17,stdin)','fgets(buf,15,stdin)','fgets(buf,20,stdin)'],'fgets的长度参数包含结尾空字符所需的空间。16允许最多15个字符加终止符；15只能容纳最多14个字符，17和20会要求超过数组容量的空间。'),
'public-C01-K006:practice':('C17中，函数体内有数组定义 char s[]="cat";，它不是函数形参。表达式sizeof s得到的字节数是多少？',['4','3','5','2'],'s的元素依次为c、a、t和结尾空字符，共4个char。C规定sizeof(char)为1，所以sizeof s为4；该处sizeof不将数组转换为指针。'),
'public-C01-K008:practice':('C17中定义 int f(int n){ if(n<=0) return 1; return n*f(n-1); }。本题只执行f(3)，并假定调用资源充足；返回的整数是多少？',['6','3','9','1'],'本次调用沿f(3)、f(2)、f(1)、f(0)展开，在f(0)返回1，再得到1、2、6。实际调用的n均在0到3，所有乘法结果均可由int表示；不讨论其他输入。'),
'public-C01-K008:retest':('递归函数只接受非负整数n，并约定遇到n==0立即返回。对于n>0，以下哪个递归实参能保证逐步到达0，且不会先进入负数？',['n-1','n','n+1','n-2'],'n每次减1，从非负整数经有限步到达0。n保持不变不推进；n+1远离0；n-2在奇数输入时会跨过0而变负。'),
'public-C01-K011:practice':('C17中已包含<stdlib.h>，当前实现sizeof(int)==4且sizeof(int*)==8。希望恰好申请一个int所需的字节数，下列哪个声明正确？',['int *p=malloc(sizeof *p);','int *p=malloc(sizeof p);','int *p=malloc(sizeof(char));','int *p=malloc(0);'],'sizeof *p为int大小4，恰好符合题意。sizeof p为指针大小8，虽可能足够但不是恰好4；sizeof(char)为1不足；零字节分配不能用于存储该int。使用前仍需检查分配成功。'),
'public-C01-K012:retest':('C17中已包含<stdio.h>，fp为成功打开的可读文本流，buf是函数体内的char[32]数组。循环条件要同时尝试读入一行并判断是否读入成功，应选择哪项？',['fgets(buf,sizeof buf,fp)!=NULL','feof(fp)==0','fp!=NULL','ferror(fp)==0'],'fgets成功才返回非空指针，适合作为边读取边判断的循环条件。feof、ferror只查询已有流状态，不执行读取；fp非空仅表示持有流指针，也不完成本次读取。')}
def save():
    for k,p in paths.items():p.write_text(json.dumps(state[k],ensure_ascii=False,indent=2),encoding='utf-8')
if os.environ.get('ZHIXING_TEACHING_REVISION_PLAN'):
    changes=json.loads((root/os.environ['ZHIXING_TEACHING_REVISION_PLAN']).read_text(encoding='utf-8'))
assert manifest['course_id']==package['course_id']
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
    response=client.post('/auth/login',json={'username':'admin','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
    try:
        for key,(prompt,options,explanation) in changes.items():
            entry=next((c for c in revision['changes'] if c['key']==key and c['new_question']['prompt']==prompt),None)
            if entry and entry.get('completed'):continue
            sid,phase=key.split(':');unit=next(u for u in package['units'] if u['skill_id']==sid)
            if entry is None:
                old=manifest['questions'][key]['version_id'];old_review=reviews['reviews'][key]
                assert old_review['status'] in ('failed','unavailable') and old_review['question_version_id']==old
                original=next(q for q in unit['questions'] if q['phase']==phase)
                shift=len(revision['changes'])%4;rotated=options[shift:]+options[:shift]
                updated={**original,'prompt':prompt,'options':rotated,'answer':rotated.index(options[0]),'explanation':explanation}
                assert len(set(options))==len(options)==4 and all(isinstance(o,str) and o.strip() for o in options)
                payload={'course_id':package['course_id'],'skill_id':sid,'kind':'choice',**updated,'source':package['source_marker']+'-revision；AI原创修订待审核；旧草稿 '+old+'；参考 '+unit['source_url']}
                response=client.post('/learning/questions',json=payload);response.raise_for_status();created=response.json();assert created['status']=='draft'
                entry=dict(key=key,old_version_id=old,new_version_id=created['id'],old_question=original,new_question=updated,original_review=old_review,old_disabled=False,completed=False)
                revision['changes'].append(entry);save()
            if not entry['old_disabled']:
                response=client.post('/learning/questions/'+entry['old_version_id']+'/disable');response.raise_for_status();entry['old_disabled']=True;save()
            unit['questions']=[entry['new_question'] if q['phase']==phase else q for q in unit['questions']]
            manifest['questions'][key]={'version_id':entry['new_version_id'],'status':'draft','supersedes_version_id':entry['old_version_id']}
            reviews.setdefault('revision_review_history',[]).append({'key':key,**entry['original_review']})
            reviews['reviews'].pop(key,None);entry['completed']=True;save()
    finally:client.post('/auth/logout')
print(json.dumps({'revised':len(revision['changes']),'published':False}))
