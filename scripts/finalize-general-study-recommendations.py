"""Resolve every catalogue candidate as optional study advice or a rejected edge.

The technical reasoning is editorial synthesis; source URLs are background
references, not claims that an institution mandates this exact local edge.
"""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1];path=root/'output/course-prerequisite-candidates-20261208.json'
data=json.loads(path.read_text(encoding='utf-8'))
register=json.loads((root/'output/course-prerequisite-source-register-20261208.json').read_text(encoding='utf-8'))
sources={r['course_id']:r for r in register['records']}
rejected={
 (3,10,11):'复合知识点包含最小生成树，不能把图遍历设为整个复合知识点的统一先修。',
 (9,6,8):'存储层次与地址译码相关，但不足以证明这一固定依赖方向。',
 (13,7,9):'多核体系结构概览与存储一致性关系交织，不宜固定为单向先修。',
 (15,7,8):'质量保证范围大于测试设计，不能把局部活动当作整体知识的先修。',
 (16,8,10):'性能分析并非每项工程交付的共同先修，属于交付检查的一种活动。',
 (24,7,8):'日志、检测和响应互相关联，不能用入侵检测为日志与响应统一设前置关系。',
 (27,1,2):'虚拟机与容器采用不同隔离抽象；对比学习不等于先修依赖。',
 (31,3,4):'定时器可以用轮询方式使用，中断不是定时器概念的一般先修。',
 (33,4,8):'模块功能验证可先于IP集成，不应将集成规定为功能验证的前置知识。',
 (35,6,7):'组合恒等式可以通过多种方法证明，递推关系不是共同前置。',
 (36,3,4):'混合策略是策略表示，和均衡概念应区分，当前方向缺少充分依据。'}
notes={
2:['先定义状态、目标与约束，再理解搜索策略如何作用于模型。','训练和测试的角色属于机器学习流程，先了解流程有助于理解数据划分。','在训练数据与测试数据的区分下解释泛化评价及数据泄漏。'],
4:['命题及逻辑连接词为命题层面的推理规则提供表达基础。','量词及谓词为涉及对象的逻辑证明提供表达基础。','等价关系与偏序是具备特殊性质的二元关系，建议先理解二元关系。'],
5:['逻辑表达式化简使用布尔代数恒等式与运算性质。','组合逻辑通过门级实现和真值表表达输入输出关系。','时序逻辑分析需理解存储元件状态及触发更新行为。'],
7:['寻址方式描述指令如何引用寄存器及内存操作数。','汇编循环通常用条件判断及跳转构成重复控制流。','调用约定在过程调用场景中约定参数、返回值及栈/寄存器责任。'],
8:['关系代数对关系及其属性执行运算，建议先理解关系模型。','关系型SQL查询及连接操作以关系、行和列为表达背景。','并发控制方法用于约束事务交错执行及隔离性，建议先了解事务目标。'],
9:['控制器解释指令并产生控制行为，建议先了解指令格式与语义。','Cache位于存储层次中，先理解层次及局部性有助于分析命中与代价。'],
10:['进程调度需要理解被调度的执行实体及其状态。','同步互斥讨论并发执行实体对共享资源的访问。','虚拟内存在地址空间与存储管理背景下讨论映射与保护。'],
11:['网络分层有助于定位UDP/TCP的职责及上下层接口。','路由需要理解IP寻址、网络前缀及目的网络。','可靠传输及拥塞控制是理解TCP机制的进一步内容；不意味着UDP提供这些保证。'],
12:['自顶向下语法分析依据文法的产生式识别语言结构。','自底向上分析依据文法产生式对输入进行归约。','有类型的编译流程中，语义检查结果为生成合法中间表示提供信息。'],
13:['体系结构权衡需要先明确性能指标及工作负载。','学习多发射和乱序机制前，先理解数据、控制及结构冒险有助于解释依赖处理。'],
14:['先理解渐近分析有助于比较分治算法的时间与空间代价，不表示无法先理解分治思想。','递归及递推为解释动态规划的状态依赖及计算顺序提供背景。','理解复杂性类别后再学习归约如何证明NP完全性。'],
15:['用例及领域模型表达需求中的参与者、行为及概念。','设计原则为比较体系结构方案的模块边界与依赖提供判断背景。'],
16:['问题分解与抽象有助于确定模块职责及接口。','在可运行的单元测试保护下进行重构，有助于检查行为保持。'],
19:['启发式搜索在状态、动作、目标及搜索空间表示的基础上增加估价信息。','逻辑推理需要先明确命题、谓词等知识表示形式。','概率推理需要先明确变量及其关系的表示；概率数学背景仍应单独补充。'],
20:['分类与判别需要明确输入特征及其表示。','基于滤波的边缘及局部特征方法使用图像邻域与卷积等处理背景。','先理解分类任务及预测结果，有助于解释混淆矩阵等评价指标。'],
21:['在张量框架中实现多层感知机时，张量表示及自动微分有助于实现计算与训练。','在多层感知机场景中解释反向传播如何沿层间计算图传递梯度。','在梯度训练场景中，先理解梯度如何取得，再比较优化算法的参数更新方法。'],
22:['MDP给出状态、动作、奖励和转移背景，用于定义策略回报及价值。','Bellman方程描述价值与后继价值之间的递归关系。','基于Bellman更新的策略/价值迭代是MDP动态规划的重要方法。','Q学习是时序差分控制方法，理解TD目标有助于理解Q值更新。'],
23:['在需要分词或文本规范化的语言模型流程中，先理解输入符号的构造；并非所有模型都采用同一分词器。','在词向量特征驱动的文本分类流程中，先理解向量表示有助于理解分类器输入。','在基于注意力/Transformer的预训练流程中，先理解注意力结构；并非所有预训练都依赖注意力。'],
24:['先明确保护目标、主体及攻击假设，有助于选择和评价身份认证方案。','身份认证提供主体身份信息，访问控制进一步决定该主体可以执行哪些操作。'],
25:['常见公钥密码使用模运算等数论工具，先理解相关数论有助于学习这些方案，不代表全部方案使用同一种数学基础。','分组工作模式描述如何组合调用分组密码原语，建议先了解对称密码。','常见数字签名基于公钥验证框架，先理解公钥/私钥职责有助于学习签名与验证。'],
26:['逻辑时钟用于消息传递系统中的事件排序，先了解通信与故障假设有助于解释其保证范围。','一致性模型约束并发操作可观察的结果，需明确通信、节点及故障假设。','在副本机制支撑的恢复方案中，先理解复制状态及副本差异；不泛指所有恢复手段。'],
27:['在使用分布式文件系统的批处理体系中，先了解数据存储与访问接口；不表示全部批处理依赖分布式文件系统。','在分区数据的分布式批处理体系中，理解分区有助于解释任务划分、数据局部性及交换。'],
28:['坐标变换作用于几何对象及其表示，建议先了解几何表示。','投影把坐标映射到视图/图像空间，建议先了解坐标变换。','在光栅化渲染管线中，先了解片元生成有助于理解纹理坐标插值与采样；不表示纹理只能用于光栅化。'],
29:['数字音频表示涉及时间采样与幅值量化，建议先了解采样量化概念。','数字图像表示涉及空间采样与颜色量化，建议先了解采样量化概念。','视频编码组合使用预测与压缩机制，先了解压缩编码有助于比较这些机制。'],
30:['用户研究为任务分析提供用户目标、行为及情境资料。','任务分析有助于确定原型应支持的操作流程，不排除迭代中重新分析任务。','可交互原型提供可用性测试的测试对象；测试也可针对已有成品进行。'],
31:['理解处理器与外设后，学习存储映射如何组织外设寄存器及地址访问。','结合嵌入式软件架构选择实时任务组织与调度方式；该关系为学习背景建议。'],
32:['并行性能模型为选择性能测量指标及解释加速比提供框架。','任务/数据并行模式有助于组织共享内存程序中的工作划分。','在并行负载均衡中理解同步及通信开销，有助于评价工作迁移成本。'],
33:['系统规格为软硬件功能划分提供约束、指标及接口要求。','在HDL集成流程中理解模块端口、信号和时序描述，有助于完成IP连接；不表示所有IP集成都必须手写HDL。'],
34:['模型检测使用命题及时序逻辑表达需要检查的性质。','不变量是在系统转换过程中保持的性质，建议先了解转换系统。','精化讨论规格与更具体实现之间的保持关系，建议先理解形式规格。'],
35:['排列组合是计数方法，先掌握基本计数原理有助于选择计数策略。','在集合计数场景中，容斥处理重叠，先理解排列组合有助于构造基础计数。'],
36:['Nash均衡以参与者策略及收益表示为背景。','激励相容是机制设计中的性质，需先理解机制与参与者激励。']}
resolved=[]
for course in data['courses']:
    number=int(course['course_id'].split('C')[-1]);remaining=[]
    for edge in course['candidates']:
        if edge['active'] or edge['review_status']=='rejected_as_prerequisite':continue
        before=int(edge['before_id'].split('K')[-1]);after=int(edge['after_id'].split('K')[-1])
        rejection=rejected.get((number,before,after))
        if number in (17,18):rejection='这是工程/毕业设计的活动流程，暂不作为可测知识点之间的先修关系；应由项目里程碑表达。'
        if rejection:
            edge.update(review_status='rejected_as_prerequisite',review_note=rejection)
        else:remaining.append(edge)
    if remaining:
        assert len(notes[number])==len(remaining),(number,len(notes.get(number,[])),len(remaining))
        for edge,note in zip(remaining,notes[number]):
            source=sources[course['course_id']]
            edge.update(source_url=source['source_url'],source_review_note=note,
                        source_scope='来源用于技术/课程背景参考；依赖方向为编辑性学习建议，不声称来源规定了本项目这一先修边。',
                        review_status='reviewed_optional_study_advice',reviewer_kind='assistant_editorial_review',checked_at='2026-12-08',
                        local_official_approval=False,student_unlock_effect=False)
    resolved.append({'course_id':course['course_id'],'active':sum(e['active'] for e in course['candidates']),
                     'ready_optional_advice':len(remaining),'rejected':sum(e['review_status']=='rejected_as_prerequisite' for e in course['candidates'])})
path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
report={'courses_reviewed':36,'course_results':resolved,'required_changes':0,'scope':'通用学习建议整理，不是学校必修先修认证',
        'approved_optional_candidates':sum(c['ready_optional_advice'] for c in resolved),'rejected':sum(c['rejected'] for c in resolved)}
(root/'output/course-prerequisite-final-editorial-review-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ('courses_reviewed','approved_optional_candidates','rejected','required_changes')}))
