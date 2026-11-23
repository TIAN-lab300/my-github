import {useEffect,useState} from 'react';
import {api,ApiError} from './api';

type DailyTime = {date:string; timezone:string; minutes:number; version:number};
const endpoint='/learning-records/today-time';

export function StudyTime({studentId,onSaved}:{studentId:string;onSaved:()=>void}){
 const storageKey='zhixing-study-timer:'+studentId;
 const [started,setStarted]=useState<number|null>(()=>Number(localStorage.getItem(storageKey))||null);
 const [clock,setClock]=useState(Date.now);
 const [record,setRecord]=useState<DailyTime|null>(null);
 const draftKey=storageKey+':minutes';
 const [minutes,setMinutes]=useState(()=>localStorage.getItem(draftKey)||'');
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const [message,setMessage]=useState('');
 const [needsRestart,setNeedsRestart]=useState(false);
 function updateDraft(value:string){localStorage.setItem(draftKey,value);setMinutes(value)}
 function apply(value:DailyTime){setRecord(value);setMinutes(localStorage.getItem(draftKey)??String(value.minutes))}
 function showError(e:unknown){
  const missing=e instanceof ApiError&&(e.status===405||(e.status===404&&e.message==='Not Found'));
  setNeedsRestart(missing);
  setError(missing?'当前服务还未载入学习时长功能。重启服务后可保存，已填分钟暂存在此浏览器。':(e as Error).message);
 }
 useEffect(()=>{
  let active=true;
  api<DailyTime>(endpoint).then(value=>{if(active)apply(value)}).catch(e=>{if(active)showError(e)});
  return ()=>{active=false};
 },[]);
 useEffect(()=>{
  if(started===null)return;
  setClock(Date.now());
  const timer=window.setInterval(()=>setClock(Date.now()),1000);
  return ()=>window.clearInterval(timer);
 },[started]);
 const seconds=started===null?0:Math.max(0,Math.floor((clock-started)/1000));
 const duration=[Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60].map(n=>String(n).padStart(2,'0')).join(':');
 return <section className="card" aria-label="今日学习时长">
  <h2>今日学习时长</h2>
  <p className="muted">记录还没通过课程学习、测验或打卡记过的时间。已保存的分钟会计入路径排期使用的学习预算。</p>
  <div className="actions">
   <strong aria-label="本次计时">{duration}</strong>
   {started===null?<button type="button" disabled={busy} onClick={()=>{
    const now=Date.now();localStorage.setItem(storageKey,String(now));setStarted(now);setClock(now);setMessage('');
   }}>开始计时</button>:<button type="button" disabled={busy} onClick={()=>{
    const elapsed=Math.max(0,Math.floor((Date.now()-started)/60000));
    if(elapsed)updateDraft(String(Math.min(1440,(Number(minutes)||0)+elapsed)));
    localStorage.removeItem(storageKey);setStarted(null);
    setMessage(elapsed?'计时分钟已填入，核对后保存。':'本次计时不足一分钟，可手动填写。');
   }}>结束计时</button>}
  </div>
  <form onSubmit={async e=>{
   e.preventDefault();
   if(!record||busy||started!==null)return;
   setBusy(true);setError('');setMessage('');
   try{
    const saved=await api<DailyTime>(endpoint,'PUT',{date:record.date,version:record.version,minutes:Number(minutes)});
    localStorage.removeItem(draftKey);apply(saved);setNeedsRestart(false);
    setMessage('今日学习时长已保存。');onSaved();
   }catch(e){showError(e)}finally{setBusy(false)}
  }}>
   <label className="field">今日未单独记录的学习分钟
    <input type="number" min={0} max={1440} step={1} required disabled={busy} value={minutes} onChange={e=>updateDraft(e.target.value)}/>
   </label>
   {record&&<p className="muted">{record.date} · 已保存 {record.minutes} 分钟</p>}
   <button className="primary" disabled={!record||busy||started!==null}>保存今日时长</button>
  </form>
  {message&&<p role="status">{message}</p>}
  {error&&<div role="alert">{error} {!needsRestart&&<button type="button" disabled={busy} onClick={async()=>{
   setBusy(true);try{apply(await api<DailyTime>(endpoint));setError('');setNeedsRestart(false)}catch(e){showError(e)}finally{setBusy(false)}
  }}>重新读取记录</button>}</div>}
 </section>
}
