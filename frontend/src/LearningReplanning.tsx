import { PlanningDetails } from './PlanningDetails';
import { useEffect, useRef, useState } from 'react';
import { api } from './api';

type Run = {id:string; kind:string; status:string; error:string|null; can_retry_review?:boolean};
type PathSummary = {id:string; status:string; reason:string};
type Overview = {
  diagnosed:boolean;
  scope_warning?:string;
  time_variance?:{planned:number; actual:number};
  auto:{enabled:boolean; engine:'local'|'cloud'; error:string|null}|null;
  runs:Run[];
  paths:PathSummary[];
};
type Plan = {
  id:string; status:string; source_refresh_required?:boolean; requires_refresh?:boolean;
  validation:{schedule?:{date:string; minutes:number}[]; triggers?:string[]; diff?:{scope:string; before_remaining_minutes:number; after_remaining_minutes:number}; cloud_outputs?:{replan?:{reason:string}}};
  tasks:Activity[]; remediations:Activity[];
};
type Activity = {
  id:string; name:string; instructions?:string; minutes:number; locked?:boolean;
  material_status?:string;
  workload?:{pages:number; video_minutes:number; exercises:number};
  assessment_source?:{diagnosis_status?:string};
  progress_history?:{minutes:number; proportion:number}[];
  dates?:{date:string; minutes:number; activity?:string; deliverable?:string}[];
  checkin?:{minutes:number; proportion:number};
  citations?:{resource_id:string; version_id:string}[];
};
const statuses:Record<string,string>={queued:'排队中',running:'生成中',succeeded:'已生成',failed:'失败',no_work:'暂无待学任务',interrupted:'已中断',cancelled:'已取消'};
const isRunning=(run:Run)=>['queued','running'].includes(run.status);

export function LearningReplanning({goalId,archived,diagnosisAttempt}:{goalId:string; archived:boolean; diagnosisAttempt?:string}) {
  const base='/goals/'+goalId;
  const [overview,setOverview]=useState<Overview>();
  const [plan,setPlan]=useState<Plan>();
  const [quiz,setQuiz]=useState<{id:string; itemId:string; questions:{id:string; prompt:string; options:string[]}[]; result?:{score:number}}>();
  const quizRef=useRef<HTMLElement>(null);
  useEffect(()=>{if(quiz?.id)quizRef.current?.scrollIntoView({behavior:'smooth',block:'start'})},[quiz?.id]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [engine,setEngine]=useState<'local'|'cloud'>('local');
  const pending=overview?.runs.some(isRunning);
  const active=overview?.paths.find(p=>p.status==='active');

  async function load() {
    setOverview(await api<Overview>(base+'/learning-plans'));
  }
  useEffect(()=>{
    let live=true;
    async function refresh() {
      try {
        const result=await api<Overview>(base+'/learning-plans');
        if(live)setOverview(result);
      } catch(e) {if(live)setError((e as Error).message)}
    }
    void refresh();
    const timer=window.setInterval(()=>{void refresh()},pending?1500:8000);
    return ()=>{live=false;window.clearInterval(timer)};
  },[base,pending,diagnosisAttempt]);

  async function work(fn:()=>Promise<void>) {
    setBusy(true);
    setError('');
    try{await fn();await load()}catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  async function openPractice(pathId:string,itemId:string) {
    const session=await api('/paths/'+pathId+'/items/'+itemId+'/assessment');
    setQuiz({...session,itemId});
  }
  async function open(id:string) {setPlan(await api<Plan>('/paths/'+id));setQuiz(undefined)}
  return <div>
    {error&&<p role="alert" className="error">{error}</p>}
    {overview&&<>
      {!overview.diagnosed&&<p>确认学习内容后即可排期。知识测验可按需要完成。</p>}
      {!archived&&<>
        <label className="field">规划方式<select value={engine} onChange={e=>setEngine(e.target.value as typeof engine)}>
          <option value="local">本地规则</option><option value="cloud">云端估时（发送学习内容和估计学习量）</option>
        </select></label>
        <button type="button" disabled={busy||pending} onClick={()=>void work(async()=>{
          await api(base+(active?'/replan-previews':'/planning-runs')+'?engine='+engine,'POST',{});
        })}>{active?'生成重规划预览':'生成首次学习路径'}</button>
        {overview.auto&&<div className="actions">
          <button type="button" disabled={busy} onClick={()=>void work(async()=>{
            await api(base+'/replan-settings','PUT',{enabled:!overview.auto?.enabled,engine});
          })}>{overview.auto.enabled?'关闭自动重规划':'开启自动重规划（'+(engine==='local'?'本地':'云端')+'）'}</button>
          {overview.auto.enabled&&<span>当前使用{overview.auto.engine==='cloud'?'云端模型':'本地规则'}生成候选，确认后生效。</span>}
        </div>}
      </>}
      {overview.scope_warning&&<p role="status">{overview.scope_warning}</p>}
      {overview.time_variance&&<p role="status">今日预计 {overview.time_variance.planned} 分钟，已记录 {overview.time_variance.actual} 分钟。可以重新安排剩余学习。</p>}
      {overview.auto?.error&&<p role="status">{overview.auto.error}</p>}
      {overview.runs.length>0&&<details open={pending||undefined}><summary>规划运行记录</summary>{overview.runs.map(r=><p key={r.id}>{r.kind==='replan'?'重规划':'首次规划'} · {statuses[r.status]||r.status}{r.error&&' · '+r.error}{r.can_retry_review&&!archived&&<button disabled={busy||pending} onClick={()=>void work(async()=>{await api('/planning-runs/'+r.id+'/retry-review','POST')})}>重试云端审查</button>}</p>)}</details>}
      <div className="actions">{overview.paths.map(p=><button key={p.id} disabled={busy} onClick={()=>void work(()=>open(p.id))}>{p.status==='active'?'查看当前路径':'查看候选预览'}</button>)}</div>
    </>}
    {plan&&<section aria-label="路径详情">
      <h4>{plan.status==='active'?'当前学习路径':'学习路径预览'}</h4>
      {plan.source_refresh_required?<p>资料权限或版本已变化，请重新生成。</p>:<>
        <h5>每日学习安排</h5>
        {plan.validation.schedule?.map(day=><div key={day.date}><strong>{day.date} · {day.minutes} 分钟</strong>
          {[...plan.tasks,...plan.remediations].flatMap(item=>(item.dates||[]).filter(entry=>entry.date===day.date).map(entry=>
            <p key={item.id}>{item.name} · {entry.minutes} 分钟{entry.activity&&<><br/>{entry.activity}</>}{entry.deliverable&&<><br/>完成标志：{entry.deliverable}</>}</p>
          ))}
        </div>)}
        <details><summary>查看规划依据、差异与补强任务</summary>
          <PlanningDetails path={plan} onChanged={()=>void work(()=>open(plan.id))}
            onPractice={(value:{path_id:string;item_id:string})=>void work(()=>openPractice(value.path_id,value.item_id))}/>
        </details>
        {[...plan.tasks,...plan.remediations].map(item=><article key={item.id}>
          <h5>{item.name} · 本版计划 {item.minutes} 分钟</h5><p>{item.instructions}</p>
          {item.workload&&<p>估算依据：阅读 {item.workload.pages} 页、视频 {item.workload.video_minutes} 分钟、练习 {item.workload.exercises} 项。</p>}
          {item.material_status==='missing'&&<p>待补资料</p>}
          {item.assessment_source?.diagnosis_status==='unknown'&&<p>可选知识测验</p>}
          {!!item.progress_history?.length&&<p>历史已学 {item.progress_history.reduce((sum,entry)=>sum+entry.minutes,0)} 分钟。本版进度从剩余工作开始记录。</p>}
          {item.citations?.map(c=><p key={c.version_id}><a href={'/api/v1/resources/'+c.resource_id+'/versions/'+c.version_id+'/download'}>打开关联资料</a></p>)}
          {plan.status==='active'&&!archived&&<form onSubmit={e=>{
            e.preventDefault();
            const values=new FormData(e.currentTarget);
            void work(async()=>{
              await api('/check-ins','POST',{path_id:plan.id,item_id:item.id,minutes:Number(values.get('minutes')),proportion:Number(values.get('percent'))/100,difficulty:'普通',note:''});
              await open(plan.id);
            });
          }}>
            <fieldset disabled={busy||item.locked}>
              <label>累计分钟<input name="minutes" type="number" min={item.checkin?.minutes??1} max={1440} defaultValue={item.checkin?.minutes??1} required/></label>
              <label>完成百分比<input name="percent" type="number" min={(item.checkin?.proportion??0)*100} max={100} defaultValue={(item.checkin?.proportion??0)*100} required/></label>
              <button type="submit">保存进度</button>
            </fieldset>
          </form>}
          {plan.status==='active'&&!archived&&<button disabled={busy||item.locked} onClick={()=>void work(async()=>{
            await openPractice(plan.id,item.id);
          })}>打开知识测验</button>}
          {item.locked&&<p>先修尚未达标</p>}
        </article>)}
      </>}
      {quiz&&<section ref={quizRef} aria-label="知识测验"><h5>知识测验</h5>{quiz.result?<p>测验已提交 · 得分 {quiz.result.score}</p>:<form onSubmit={e=>{
            e.preventDefault();
            const answers=Object.fromEntries(new FormData(e.currentTarget));
            void work(async()=>{
              const result=await api('/assessment-sessions/'+quiz.id+'/submit','POST',{answers});
              setPlan(await api<Plan>('/paths/'+plan.id));
              setQuiz({...quiz,result:result.result});
            });
          }}>
            {quiz.questions.map(q=><fieldset key={q.id} disabled={busy}><legend>{q.prompt}</legend>
              {q.options.map((option,i)=><label className="choice" key={i}><input type="radio" name={q.id} value={i} required/>{option}</label>)}
            </fieldset>)}
            <button disabled={busy}>提交测验</button>
          </form>}</section>}
      {!archived&&['active','pending_acceptance'].includes(plan.status)&&<button disabled={busy} onClick={()=>{
        if(window.confirm(plan.status==='active'?'删除当前学习路径？将释放剩余预约，并保留已记录的学习进度。':'删除这份路径预览？')) {
          void work(async()=>{await api('/paths/'+plan.id,'DELETE');setPlan(undefined);setQuiz(undefined)});
        }
      }}>删除{plan.status==='active'?'学习路径':'预览'}</button>}
      {!archived&&plan.status==='pending_acceptance'&&<div className="actions">
        <button disabled={busy||plan.source_refresh_required||plan.requires_refresh} onClick={()=>void work(async()=>{await api('/paths/'+plan.id+'/accept','POST');await open(plan.id)})}>保存学习路径</button>
        <button disabled={busy} onClick={()=>void work(async()=>{await api('/paths/'+plan.id+'/reject','POST');setPlan(undefined)})}>拒绝候选</button>
        {plan.requires_refresh&&<p>规划输入已变化，请重新生成预览。</p>}
      </div>}
    </section>}
  </div>;
}
