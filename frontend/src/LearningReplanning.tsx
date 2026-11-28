import {DailyStudy} from './DailyStudy';
import { PlanningDetails } from './PlanningDetails';
import { useEffect, useState } from 'react';
import { api } from './api';

type Run = {id:string; created_at:string; kind:string; status:string; error:string|null; can_retry_review?:boolean};
type PathSummary = {id:string; status:string; reason:string; created_at:string};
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
  mastery_probability?:number|null;
  mastery_time_percent?:number;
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
  const [engine,setEngine]=useState<'local'|'cloud'>('local');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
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
  async function open(id:string) {setPlan(await api<Plan>('/paths/'+id))}
  function pathDetails(plan:Plan) {
    return <section aria-label="路径详情">
      <h4>{plan.status==='active'?'当前学习路径':'学习路径预览'}</h4>
      {plan.source_refresh_required?<p>资料权限或版本已变化，请重新生成。</p>:<>
        <h5>每日学习安排</h5>
        {plan.validation.schedule?.map(day=><div key={day.date}><strong>{day.date} · {day.minutes} 分钟</strong>
          {[...plan.tasks,...plan.remediations].flatMap(item=>(item.dates||[]).filter(entry=>entry.date===day.date).map(entry=>
            <p key={item.id}>{item.name} · {entry.minutes} 分钟{entry.activity&&<><br/>{entry.activity}</>}{entry.deliverable&&<><br/>完成标志：{entry.deliverable}</>}</p>
          ))}
        </div>)}
        <details><summary>查看规划依据、差异与补强任务</summary>
          <PlanningDetails path={plan} onChanged={()=>void work(()=>open(plan.id))}/>
        </details>
        {[...plan.tasks,...plan.remediations].map(item=><article key={item.id}>
          <h5>{item.name} · 本版计划 {item.minutes} 分钟</h5><p>{item.instructions}</p>
          {item.mastery_time_percent!==undefined&&<p>{item.mastery_probability==null?'尚无测验证据 · 按基础时长安排':`知识点掌握度 ${Math.round(item.mastery_probability*100)}% · ${item.mastery_time_percent>100?'增加补强时间':item.mastery_time_percent<100?'缩短为巩固时间':'按基础时长安排'}`}</p>}
          {item.workload&&<p>估算依据：阅读 {item.workload.pages} 页、视频 {item.workload.video_minutes} 分钟、练习 {item.workload.exercises} 项。</p>}
          {item.material_status==='missing'&&<p>待补资料</p>}
          {!!item.progress_history?.length&&<p>历史已学 {item.progress_history.reduce((sum,entry)=>sum+entry.minutes,0)} 分钟。本版进度从剩余工作开始记录。</p>}
          {item.citations?.map(c=><p key={c.version_id}><a href={'/api/v1/resources/'+c.resource_id+'/versions/'+c.version_id+'/download'}>打开关联资料</a></p>)}
          {item.locked&&<p>先修尚未达标</p>}
        </article>)}
      </>}
      {plan.status==='active'&&!archived&&<DailyStudy key={plan.id} pathId={plan.id}
        items={[...plan.tasks,...plan.remediations].filter(item=>!item.locked)} onChanged={load}/>}
      {!archived&&['active','pending_acceptance'].includes(plan.status)&&<button disabled={busy} onClick={()=>{
        if(window.confirm(plan.status==='active'?'删除当前学习路径？将释放剩余预约，并保留已记录的学习进度。':'删除这份路径预览？')) {
          void work(async()=>{await api('/paths/'+plan.id,'DELETE');setPlan(undefined)});
        }
      }}>删除{plan.status==='active'?'学习路径':'预览'}</button>}
      {!archived&&plan.status==='pending_acceptance'&&<div className="actions">
        <button disabled={busy||plan.source_refresh_required||plan.requires_refresh} onClick={()=>void work(async()=>{await api('/paths/'+plan.id+'/accept','POST');await open(plan.id)})}>保存学习路径</button>
        <button disabled={busy} onClick={()=>void work(async()=>{await api('/paths/'+plan.id+'/reject','POST');setPlan(undefined)})}>拒绝候选</button>
        {plan.requires_refresh&&<p>规划输入已变化，请重新生成预览。</p>}
      </div>}
    </section>;
  }
  return <div>
    {error&&<p role="alert" className="error">{error}</p>}
    {overview&&<>
      {!overview.diagnosed&&<p>确认学习内容后即可排期。保存路径后，再记录每日学习并完成对应测验。</p>}
      {!archived&&<div className="planning-toolbar">
        <div className="planning-toolbar-main">
          <label className="field">生成方式<select value={engine} onChange={e=>setEngine(e.target.value as 'local'|'cloud')}>
            <option value="local">默认生成</option><option value="cloud">模型智能生成</option>
          </select></label>
          <button className="primary" disabled={busy||pending} onClick={()=>void work(async()=>{
            await api(base+(active?'/replan-previews':'/planning-runs')+'?engine='+engine,'POST',{});
          })}>{pending?'正在生成…':active?'生成路径重规划':'生成路径规划'}</button>
        </div>
        {active&&overview.auto&&<div className="planning-toolbar-auto">
          <span>自动重规划 · {overview.auto.enabled?'已开启':'已关闭'}</span>
          <button disabled={busy} onClick={()=>void work(async()=>{
            await api(base+'/replan-settings','PUT',{enabled:!overview.auto?.enabled,engine});
          })}>{overview.auto.enabled?'关闭':'开启'}</button>
        </div>}
      </div>}
      {overview.scope_warning&&<p role="status">{overview.scope_warning}</p>}
      {overview.time_variance&&<p role="status">今日预计 {overview.time_variance.planned} 分钟，已记录 {overview.time_variance.actual} 分钟。可以重新安排剩余学习。</p>}
      {overview.auto?.error&&<p role="status">{overview.auto.error}</p>}
      {overview.runs.length>0&&<details className="planning-run-history" open={pending||undefined}>
        <summary>规划运行记录 <span>{overview.runs.length} 条</span></summary>
        {overview.runs.map(r=><div className="planning-run-row" key={r.id}>
          <div>
            <strong>{r.kind==='replan'?'重规划':'首次规划'}</strong>
            <span className="planning-run-status">{statuses[r.status]||r.status}</span>
            <small>{new Date(r.created_at).toLocaleString()}</small>
            {r.error&&<p>{r.error}</p>}
          </div>
          <div className="planning-run-actions">
            {r.can_retry_review&&!archived&&<button disabled={busy||pending} onClick={()=>void work(async()=>{
              await api('/planning-runs/'+r.id+'/retry-review','POST');
            })}>重试云端审查</button>}
            <button className="planning-run-delete" disabled={busy||isRunning(r)} onClick={()=>void work(async()=>{
              await api('/planning-runs/'+r.id,'DELETE');
            })}>删除记录</button>
          </div>
        </div>)}
      </details>}
      {active&&<div className="planning-path-entry">
        <button type="button" className="planning-path-toggle" aria-expanded={plan?.id===active.id} disabled={busy}
          onClick={()=>plan?.id===active.id?setPlan(undefined):void work(()=>open(active.id))}>
          <strong>当前学习路径</strong><span>{plan?.id===active.id?'收起':'展开'}</span>
        </button>
        {plan?.id===active.id&&pathDetails(plan)}
      </div>}
      {overview.paths.some(p=>p.status==='pending_acceptance')&&<section aria-label="候选路径">
        <h4>候选路径（{overview.paths.filter(p=>p.status==='pending_acceptance').length}/5）</h4>
        {overview.paths.filter(p=>p.status==='pending_acceptance').map((p,index)=><div className="planning-path-entry" key={p.id}>
          <button type="button" className="planning-path-toggle" aria-expanded={plan?.id===p.id} disabled={busy}
            onClick={()=>plan?.id===p.id?setPlan(undefined):void work(()=>open(p.id))}>
            <strong>{index===0?'最新候选':'候选 '+(index+1)}</strong>
            <small>{new Date(p.created_at).toLocaleString()}</small>
            <span>{plan?.id===p.id?'收起':'展开'}</span>
          </button>
          {plan?.id===p.id&&pathDetails(plan)}
        </div>)}
      </section>}
    </>}

  </div>;
}
