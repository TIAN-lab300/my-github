import {useEffect,useState} from 'react';
import {api} from './api';

type Node = {id:string; name:string};
type Course = Node & {skills:Node[]};
type Level = 'course'|'skill';
type Edge = {before_id:string; after_id?:string; before_name?:string; name?:string; kind:string; reason:string};
type Relations = {course_prerequisites:Edge[]; skill_prerequisites:Edge[]};

export function GraphManager(){
 const [view,setView]=useState<Level|'add'>('course');
 const [level,setLevel]=useState<Level>('course');
 const [courses,setCourses]=useState<Course[]>([]);
 const [courseId,setCourseId]=useState('');
 const [skillId,setSkillId]=useState('');
 const [beforeId,setBeforeId]=useState('');
 const [relations,setRelations]=useState<Relations|null>(null);
 const [error,setError]=useState('');
 const [message,setMessage]=useState('');
 const [busy,setBusy]=useState(false);
 const course=courses.find(item=>item.id===courseId);
 const skill=course?.skills.find(item=>item.id===skillId);
 const selectedLevel=view==='add'?level:view;
 const targetId=selectedLevel==='course'?courseId:skillId;
 const available=(selectedLevel==='course'?courses:course?.skills||[]).filter(item=>item.id!==targetId);
 const skillGroups=(course?.skills||[]).filter(item=>!skillId||item.id===skillId).map(item=>({
  id:item.id,title:item.name,edges:relations?.skill_prerequisites.filter(edge=>edge.after_id===item.id)||[]
 })).filter(group=>group.edges.length);
 const groups=view==='course'
  ? [{id:courseId,title:'先学哪些课程',edges:relations?.course_prerequisites||[]}]
  : skillGroups;

 useEffect(()=>{
  let current=true;
  api<{courses:Course[]}>('/curriculum/catalog').then(({courses})=>{
   if(!current)return;
   setCourses(courses);setCourseId(courses[0]?.id||'');
  }).catch(e=>{if(current)setError(e.message)});
  return ()=>{current=false};
 },[]);
 useEffect(()=>{
  if(!courseId||view==='add')return;
  let current=true;
  api<Relations>('/learning/courses/'+encodeURIComponent(courseId)+'/structure').then(value=>{
   if(current)setRelations(value);
  }).catch(e=>{if(current)setError(e.message)});
  return ()=>{current=false};
 },[courseId,view]);

 function changeView(next:Level|'add'){
  setView(next);setRelations(null);setSkillId('');setBeforeId('');setError('');setMessage('');
 }

 return <section className="card graph-manager">
  <h2>知识图谱</h2>
  <nav className="graph-navigation" aria-label="知识图谱工作区">
   <button type="button" disabled={busy} aria-pressed={view==='course'} onClick={()=>{if(view!=='course')changeView('course')}}>课程先修</button>
   <button type="button" disabled={busy} aria-pressed={view==='skill'} onClick={()=>{if(view!=='skill')changeView('skill')}}>知识点先修</button>
   <button type="button" disabled={busy} aria-pressed={view==='add'} onClick={()=>{if(view!=='add')changeView('add')}}>增加先修关系</button>
  </nav>
  <section className="course-graph" aria-label={view==='add'?'增加先修关系':view==='course'?'课程先修关系':'知识点先修关系'}>
   {error&&<p role="alert">{error}</p>}
   {message&&<p role="status">{message}</p>}
   <div className="course-graph-controls">
    {view==='add'&&<label className="field">关系层级<select value={level} disabled={busy} onChange={e=>{setLevel(e.target.value as Level);setBeforeId('')}}>
     <option value="course">课程先修</option><option value="skill">知识点先修</option>
    </select></label>}
    <label className="field">{selectedLevel==='course'?'目标课程':'所属课程'}<select value={courseId} disabled={busy} onChange={e=>{
     const next=courses.find(item=>item.id===e.target.value);
     setCourseId(e.target.value);setSkillId(view==='add'?(next?.skills[0]?.id||''):'');setBeforeId('');setRelations(null);setError('');
    }}>
     {!courses.length&&<option value="">暂无可选课程</option>}
     {courses.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
    </select></label>
    {selectedLevel==='skill'&&<label className="field">目标知识点<select value={skillId} disabled={busy} onChange={e=>{setSkillId(e.target.value);setBeforeId('')}}>
     {view==='skill'?<option value="">全部有先修的知识点</option>:<option value="">{course?.skills.length?'请选择':'暂无知识点'}</option>}
     {course?.skills.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
    </select></label>}
   </div>
   {view==='add'?<form className="course-graph-controls" onSubmit={async e=>{
    e.preventDefault();
    if(!beforeId||!targetId||busy)return;
    const form=e.currentTarget;
    const values=new FormData(form);
    setBusy(true);setError('');setMessage('');
    try{
     await api('/admin/curriculum/prerequisites','POST',{level,before_id:beforeId,after_id:targetId,kind:values.get('kind'),reason:values.get('reason')});
     setBeforeId('');form.reset();setMessage('已添加先修关系，可在对应的先修页查看。');
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
   }}>
    <label className="field">{level==='course'?'先修课程':'先修知识点'}<select value={beforeId} disabled={busy} onChange={e=>setBeforeId(e.target.value)} required>
     <option value="">请选择</option>{available.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
    </select></label>
    <label className="field">关系类型<select name="kind" defaultValue="recommended" disabled={busy}><option value="recommended">建议先修</option><option value="required">必需先修</option></select></label>
    <label className="field">添加依据<textarea name="reason" required maxLength={1000} disabled={busy}/></label>
    <button className="primary" disabled={busy||!beforeId||!targetId}>保存先修关系</button>
   </form>:<>
    {courseId&&!relations&&!error&&<p role="status">正在读取先修关系…</p>}
    {relations&&<>
     <h3 className="graph-course-title">{view==='course'?course?.name:skill?.name||course?.name}</h3>
     {view==='skill'&&<p className="muted">本课已登记 {relations.skill_prerequisites.length} 条知识点先修关系</p>}
     {view==='skill'&&!groups.length&&<p className="muted">{skillId&&relations.skill_prerequisites.length
      ?'该知识点暂无直接先修。选择「全部有先修的知识点」可查看本课已登记的关系。'
      :'本课暂无已登记的知识点先修。'}</p>}
     {groups.map(group=><div className="graph-relationship-section" key={group.id}>
      <h4>{group.title}</h4>
      {group.edges.length?<ul className="graph-relation-grid">{group.edges.map(edge=>{
       const required=edge.kind==='required';
       return <li key={edge.before_id} className={'graph-relation-card relation-'+(required?'required':'recommended')}>
        <small>{required?'必需先修':'建议先修'}</small>
        <strong>{edge.name||edge.before_name}</strong>
        {edge.reason&&<details><summary>查看依据</summary><p>{edge.reason}</p></details>}
       </li>;
      })}</ul>:<p className="muted">暂无已登记的先修课程。</p>}
     </div>)}
    </>}
   </>}
  </section>
 </section>
}
