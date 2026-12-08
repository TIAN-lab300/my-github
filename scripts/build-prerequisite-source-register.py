import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
plan=json.loads((root/'output/course-chapter-rollout-plan-20261208.json').read_text(encoding='utf-8'))
sources={
'c':('https://ocw.mit.edu/courses/6-087-practical-programming-in-c-january-iap-2010/pages/syllabus/','MIT C课程说明，要求编程基础，非本校先修核准'),
'algo':('https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/pages/syllabus/','MIT算法课程明确编程和离散数学背景'),
'math':('https://openlearning.mit.edu/node/1449','MIT离散数学课程入口；需进一步逐条读取教材'),
'digital':('https://ocw.mit.edu/courses/6-004-computation-structures-spring-2017/pages/syllabus/','MIT数字系统及体系结构基础教学说明'),
'cpp':('https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines','C++类层次、构造析构和RAII技术原理'),
'systems':('https://www.cs.cmu.edu/afs/cs/academic/class/15213-s15/www/','CMU系统课程含机器代码、存储与并发'),
'db':('https://www.csd.cs.cmu.edu/course/15445/s26','CMU数据库课程要求系统编程及C/C++背景'),
'os':('https://www.cs.cmu.edu/~410/expectations.html','CMU操作系统课程明确系统课程及C编程背景'),
'net':('https://cs144.github.io/logistics.pdf','Stanford网络课程2025版说明；与其他年份CS110/CS111要求不可混用'),
'catalog':('https://coursecatalog.web.cmu.edu/schools-colleges/schoolofcomputerscience/courses/','CMU课程目录中的编译、理论和形式化方法说明；尚非逐条知识点依据'),
'se':('https://www.cs.cmu.edu/~charlie/courses/17-214/2019-fall/syllabus.html','CMU软件构造课程说明；仅供相关主题比对'),
'capstone':('https://www.cs.cmu.edu/education/capstones/capstone-programs/capstones-s3d','CMU工程综合项目说明；不替代本校毕业设计规章'),
'ai':('https://inst.eecs.berkeley.edu/~cs188/assets/cs188-syllabus-print-version.pdf','Berkeley AI课程建议基础编程、数据结构及离散数学背景；须和具体学期核对'),
'vision':('https://web.stanford.edu/class/cs231a/lectures/lecture1_introduction_2024.pdf','Stanford视觉课背景含线性代数、概率和编程；不直接证明本课全部知识点先后'),
'ml':('https://www.ml.cmu.edu/academics/ml-intro-classes','CMU机器学习数学和计算背景说明；用于深度学习相关背景参考'),
'rl':('https://bulletin.stanford.edu/courses/cs-234','Stanford强化学习要求编程、机器学习及数学背景'),
'nlp':('https://web.stanford.edu/class/cs224n/','Stanford自然语言处理课程，基础机器学习知识有帮助但不可一概设为强制门槛'),
'security':('https://assets.cs161.org/syllabus/cs161-print-syllabus-v1.pdf','Berkeley安全课程建议先修说明；非默认强制执行'),
'crypto':('https://cs255.stanford.edu/info.html','Stanford密码课程强调概率、模运算、证明和编程背景'),
'distributed':('https://pdos.csail.mit.edu/6.824/general.html','MIT分布式系统课程的系统编程及课程背景说明'),
'cloud':('https://www.cs.cmu.edu/~msakr/15619-s26/','CMU云计算课程强调系统、编程和调试基础'),
'graphics':('https://www2.eecs.berkeley.edu/Courses/CS184/','Berkeley图形学课程要求编程及线性代数背景'),
'hci':('https://hcii.cmu.edu/course/designing-human-centered-software','CMU人机交互课程说明设计、原型、评价及编程背景'),
'embedded':('https://undergraduate.catalog.berkeley.edu/courses/1245421/overview-aoYks','Berkeley嵌入式课程涵盖模型、实时行为及平台映射；目录内容参考'),
'parallel':('https://www.cs.cmu.edu/~418/','CMU并行课程明确系统课程背景'),
'soc':('https://eecsis.mit.edu/degree_requirements.pcgi?program=6-4','MIT数字系统实验及SoC相关目录；不是独立SoC课程的逐条先修依据'),
'comb':('https://math.mit.edu/~apost/courses/18.211/','MIT组合分析课程入口；需继续核对具体知识依赖'),
'game':('https://cs.brown.edu/courses/csci1440/','Brown算法博弈论强调算法和证明背景'),
'multimedia':('https://www.torontomu.ca/calendar/2026-2027/courses/computer-science/CPS/621/','TMU多媒体课程说明涵盖表示、压缩和检索；其外校课程号不能直接映射为本项目先修')}
mapping={1:'c',2:'ai',3:'algo',4:'math',5:'digital',6:'cpp',7:'systems',8:'db',9:'digital',10:'os',11:'net',12:'catalog',13:'parallel',14:'catalog',15:'se',16:'se',17:'capstone',18:'capstone',19:'ai',20:'vision',21:'ml',22:'rl',23:'nlp',24:'security',25:'crypto',26:'distributed',27:'cloud',28:'graphics',30:'hci',31:'embedded',32:'parallel',33:'soc',34:'catalog',35:'comb',36:'game'}
records=[]
mapping[29]='multimedia'
for c in plan['courses']:
    number=int(c['id'].split('C')[-1]);key=mapping.get(number)
    records.append({'course_id':c['id'],'course_name':c['name'],'source_url':sources[key][0] if key else None,
                    'source_scope':sources[key][1] if key else '尚未找到足够直接的原始教学依据',
                    'status':'external_reference_identified' if key else 'source_gap',
                    'specific_edge_verification_complete':False,'local_syllabus_approved':False,'checked_at':'2026-12-08'})
report={'records':records,'courses':36,'with_external_reference':sum(r['source_url'] is not None for r in records),
        'limits':'外校课程背景不等于项目全部知识点关系已核准；没有自动激活或导入外校强制要求。',
        'conflicts':[{'subject':'网络课程','issue':'不同年份课程资料出现CS110与CS111差异，必须保留版本，不能合并成两个必修要求'},
                    {'subject':'数字系统实验','issue':'历史与现行课程先修政策不同，不能把年份差异当作一条统一规则'},
                    {'subject':'AI与安全课程','issue':'来源明确区分建议背景和强制执行，不可一概设置75%解锁门槛'}]}
(root/'output/course-prerequisite-source-register-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'courses':36,'with_external_reference':report['with_external_reference'],'specific_edges_approved':0}))
