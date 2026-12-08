"""Explicit catalogue organization. Chapter order never creates prerequisite edges."""
import json,sqlite3,os,sys
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1];out=root/'output/course-chapter-rollout-20261208.json'
# Each entry is a reviewed grouping of the existing catalogue identifiers, not an official syllabus.
groups={
1:[('程序与基础表达',3),('控制流与数组',3),('函数、递归与指针',3),('复合数据与资源操作',3)],
2:[('计算思维与建模',3),('搜索、表示与学习流程',3),('学习评价与应用伦理',4)],
3:[('复杂度与线性结构',4),('字符串与树结构',4),('图结构与算法',3),('查找与排序',2)],
4:[('逻辑与证明',3),('集合、关系与映射',4),('归纳、计数与递推',3),('图论与代数结构',3)],
5:[('数制与逻辑基础',4),('组合逻辑电路',4),('时序逻辑与状态机',4)],
6:[('语言基础与类',3),('对象生命周期与封装',3),('继承与多态',2),('泛型、异常与资源管理',4)],
7:[('机器表示与寻址',3),('运算、分支与循环',4),('过程调用与数据访问',3),('语言对应与调试',2)],
8:[('关系模型与查询基础',3),('SQL与数据完整性',3),('建模与规范化',3),('性能、事务与管理',4)],
9:[('数据、指令与处理器',4),('流水线与存储层次',4),('总线与输入输出',2)],
10:[('系统接口与进程',3),('并发协调与死锁',2),('内存与虚拟内存',2),('文件、设备与保护',3)],
11:[('网络分层与链路',4),('网络层与路由',2),('传输层',2),('应用协议与诊断',2)],
12:[('编译概览与词法',3),('文法与语法分析',3),('语义与中间表示',3),('优化与目标代码',1)],
13:[('体系结构与性能',2),('流水线与指令级并行',4),('一致性与多核系统',3),('体系结构权衡',1)],
14:[('算法分析基础',2),('算法设计方法',4),('计算模型与可计算性',2),('复杂性与归约',2)],
15:[('生命周期与需求',3),('设计与配置管理',3),('测试与质量保证',2),('项目管理与演化',2)],
16:[('抽象、契约与风格',3),('模块、测试与调试',3),('重构与性能',2),('协作与交付',2)],
17:[('问题、需求与选型',3),('计划、设计与实现',3),('测试、部署与运行',2),('工程伦理与复盘',2)],
18:[('选题、文献与方案',3),('开题、实现与分析',3),('复现与学术规范',2),('论文、答辩与归档',2)],
19:[('智能体与搜索',4),('约束、表示与推理',4),('学习与伦理',2)],
20:[('特征、分类与评价',4),('图像处理与分割',3),('识别、检测与误差分析',3)],
21:[('张量与神经网络',3),('优化与正则化',2),('网络结构与注意力',3),('迁移学习与评估',2)],
22:[('决策过程与价值基础',3),('价值估计方法',3),('控制与策略学习',3),('探索与离线评价',1)],
23:[('文本表示与分类',4),('序列与句法',2),('注意力、预训练与生成',3),('评价与偏差',1)],
24:[('威胁、认证与访问控制',3),('协议、Web与网络防护',3),('检测、响应与授权测试',3),('隐私保护',1)],
25:[('安全模型与数论',2),('对称密码与工作模式',2),('公钥、哈希与签名',3),('密钥与协议分析',3)],
26:[('通信、时间与一致性',3),('复制、共识与事务',3),('恢复、容错与存储',3),('可观测性',1)],
27:[('虚拟化、容器与云服务',4),('存储与数据处理',3),('分区、治理与可靠性',3)],
28:[('几何、变换与投影',3),('裁剪、光栅与纹理',3),('着色、曲面与光线追踪',3),('渲染评价',1)],
29:[('采样与媒体表示',3),('压缩与视频编码',2),('同步、传输与检索',3),('交互与质量评价',2)],
30:[('用户、研究与任务',3),('模型、架构与原型',3),('测试、无障碍与评价',3),('隐私与伦理',1)],
31:[('处理器、存储与中断',3),('定时、接口与软件架构',3),('实时调度与驱动',2),('开发工具与可靠性',2)],
32:[('性能模型与并行模式',2),('共享内存、消息与GPU',3),('同步、均衡与访存',3),('算法与性能测量',2)],
33:[('规格、划分与描述语言',3),('IP、互连与子系统',3),('时钟、验证与时序',3),('面积功耗性能权衡',1)],
34:[('规格、逻辑与转换系统',3),('不变量、模型与程序逻辑',3),('证明、精化与工具',3),('状态空间问题',1)],
35:[('计数与组合基础',4),('生成函数、递推与恒等式',3),('图计数、构造与证明',3)],
36:[('博弈与策略均衡',4),('拍卖、机制与激励',3),('效率、计算与学习',3)]}
db=sqlite3.connect((root/'backend/data/zhixing.db').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
courses=[]
for number,sections in groups.items():
    cid=f'public-C{number:02}'
    course=dict(db.execute('SELECT id,name FROM curriculum_catalog_courses WHERE id=?',(cid,)).fetchone())
    skills=[dict(r) for r in db.execute('SELECT s.id,s.name FROM curriculum_course_skills cs JOIN curriculum_catalog_skills s ON s.id=cs.skill_id WHERE cs.course_id=? ORDER BY s.id',(cid,))]
    assert sum(size for _,size in sections)==len(skills),cid
    chapters=[];offset=0
    for title,size in sections:
        chapters.append({'title':title,'skill_ids':[s['id'] for s in skills[offset:offset+size]]});offset+=size
    if number==6:
        candidate=json.loads((root/'output/cpp-source-review-20261208.json').read_text(encoding='utf-8'))
        chapters=[{'title':c['title'],'skill_ids':c['skill_ids']} for c in candidate['candidate_chapters']]
    assigned=[s for c in chapters for s in c['skill_ids']]
    assert len(assigned)==len(set(assigned)) and set(assigned)=={s['id'] for s in skills}
    courses.append({**course,'chapters':chapters,'skill_count':len(skills)})
db.close()
plan={'basis':'依据项目已有候选知识点进行人工分组；非官方教学大纲，不生成强制先修','courses':courses,'prerequisite_changes':False}
(root/'output/course-chapter-rollout-plan-20261208.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
if '--apply' not in sys.argv:
    print(json.dumps({'courses':len(courses),'chapters':sum(len(c['chapters']) for c in courses),'skills':sum(c['skill_count'] for c in courses),'validation':'passed'}));raise SystemExit()
report=json.loads(out.read_text(encoding='utf-8')) if out.exists() else {'completed':[],'events':[]}
def save():out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
    response=client.post('/auth/login',json={'username':'admin','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
    try:
        for course in courses:
            cid=course['id']
            if cid in report['completed']:continue
            url=f'/learning/courses/{cid}/chapter-structure'
            response=client.get(url);response.raise_for_status();state=response.json()
            for chapter in course['chapters']:
                found=[c for c in state['chapters'] if c['title']==chapter['title']]
                if not found:
                    response=client.post(f'/admin/learning/courses/{cid}/chapters',json={'title':chapter['title'],'expected_revision':state['revision']});response.raise_for_status();state=response.json()
                    ident=state['created_chapter_id'];report['events'].append({'course':cid,'chapter':ident,'action':'created','title':chapter['title']});save()
                else:
                    assert len(found)==1;ident=found[0]['id']
                response=client.post(f'/admin/learning/courses/{cid}/chapter-links',json={'chapter_id':ident,'skill_ids':chapter['skill_ids'],'operation':'add','expected_revision':state['revision']});response.raise_for_status();state=response.json()
                save()
            assert state['assigned_skill_count']==course['skill_count']
            report['completed'].append(cid);save()
            print('Completed '+cid,flush=True)
    finally:client.post('/auth/logout')
print(json.dumps({'completed_courses':len(report['completed'])}))
