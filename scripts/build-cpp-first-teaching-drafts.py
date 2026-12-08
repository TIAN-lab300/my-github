"""Original mini-lessons and distinct assessment drafts; never publish automatically."""
import json,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
base='https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines'
units=[
 ('public-C06-K003','类与对象',base+'#Rc-struct',
 '''学习目标：区分类的定义与对象实例；识别实例状态、成员函数和类不变量。

类为一组对象规定数据表示及允许的操作，对象则是具有自身状态和生命周期的具体实例。定义一个类，不等于创建该类的全部对象。两个同类对象通常各自拥有非静态数据成员；修改一个实例的成员，不会因此自动修改另一个独立实例。静态成员和共享资源须另行分析，不能套用这一判断。

以账户为例，余额是对象状态，存入和支出是操作。设计接口时，应明确哪些操作可改变余额，以及操作后必须保持什么条件。若余额必须非负，构造和更新操作应共同维护该约束，而不是允许任意外部代码直接写入余额。类不变量是对象在对外可用时应满足的约束，并非简单地把所有成员设为private。

推演任务：纸上画出两个账户对象，分别标出初始余额和一次操作后的状态，再解释哪些变化只属于一个实例。复查点：是否把类名当成了对象；是否忽略静态成员或共享数据；是否说明了不变量由哪些接口维护。

本节为导学草稿，不覆盖C++对象模型、继承或并发访问的全部细节。''',[
 ('“类”和“对象”的关系，哪种描述更准确？',['类规定一类对象的表示与操作，对象是具体实例','每定义一个成员函数就自动产生一个独立对象','类与对象在所有上下文中完全等同','所有同类对象必须共享全部成员状态'],'类描述共同结构和操作；实例具有具体状态，不能混为一谈。'),
 ('两个独立的Counter对象只含普通非静态整数成员，且没有共享状态。只修改第一个对象的该成员，第二个对象通常怎样？',['其对应成员不因这次修改而自动改变','其对应成员必然同步改变','两个对象必然合并为一个对象','第二个对象必然立即销毁'],'题目明确排除了静态成员和共享状态，普通成员状态属于各自实例。'),
 ('账户对象要求余额非负，哪种设计更有助于维护这一约束？',['用构造和受控更新接口共同保证约束','让任意外部代码随时写入余额','只把类名改成Account即可','禁止定义所有成员函数'],'不变量需由对象初始化及后续状态变更共同维护，命名不能保证约束。')]),
 ('public-C06-K004','构造析构与对象生命周期',base+'#Rc-ctor',
 '''学习目标：解释构造的初始化职责，判断普通局部对象的退出清理顺序，区分对象生命周期与指针变量的可见范围。

构造函数使对象进入可使用的状态。若类声明了不变量，正常构造完成后应建立该不变量。仅仅分配了一块内存，并不意味着该类对象已经正确初始化；把所有成员一律赋零也不必然满足类的业务要求。构造过程获取资源时，还必须考虑后续步骤失败时的清理责任。

普通自动存储期局部对象在正常离开其作用域时销毁。同一作用域中，已成功构造的局部对象通常按构造完成顺序的逆序销毁。对象内部还有基类和成员子对象，其初始化顺序受语言规则约束，不能仅凭成员初始化列表的书写先后推断。这些规则应与动态分配对象的显式管理区分。

函数返回后，局部对象的生命周期可能已经结束。返回指向该对象的指针或引用，并不能让对象因为仍然被引用而继续存在；后续通过悬空引用访问对象可能导致未定义行为。需要跨调用保留结果时，可考虑按值返回，或明确由拥有者管理的动态对象及其所有权。这里不把普通悬空引用与特定临时对象寿命延长规则混为一谈。

推演任务：列出同一块中依次构造的a和b，在正常退出时标注销毁顺序；再检查一个返回局部对象引用的接口，写明引用指向的对象何时失效。复查点：是否把作用域和所有权混淆，是否考虑对象尚未成功构造的情况。

本节不把异常终止、进程被强制结束等情况视为普通作用域退出。''',[
 ('对有类不变量的对象，构造函数的主要职责是什么？',['在正常构造完成时建立可用状态和不变量','只为对象选择一个变量名','保证对象永远不会被销毁','无条件把任意资源句柄设为零'],'构造应建立对象可用状态；具体成员值取决于类的约束。'),
 ('同一作用域内先成功构造局部对象a，再成功构造b，随后正常退出，通常的销毁顺序是什么？',['先b后a','先a后b','两个对象都不会销毁','由变量名的字母顺序决定'],'普通自动局部对象在该条件下按构造完成的逆序销毁。'),
 ('函数返回其普通局部对象的引用，且没有任何延长生命周期的适用规则。调用方随后使用该引用有什么问题？',['所指对象已失效，引用可能悬空','引用一定自动复制原对象','返回引用会永久保留栈帧','编译成功就保证运行安全'],'引用本身不拥有该局部对象；对象销毁后不能继续据此访问。')]),
 ('public-C06-K012','资源管理与RAII',base+'#Rr-raii',
 '''学习目标：说明资源获取与释放的配对责任；识别RAII拥有者和非拥有引用；分析正常退出及异常展开时的清理。

RAII把资源所有权与对象生命周期联系起来。资源可以是动态内存、文件、锁或其他必须配对释放的句柄。典型做法是在对象成功构造或取得所有权时接管资源，在析构时按约定释放。这样，局部控制流的多条退出路径由同一个拥有者负责清理，而不要求每条路径都手工重复释放语句。

考虑一个已经成功打开文件的拥有者对象，随后业务操作抛出异常。若发生正常的C++栈展开且该对象位于被退出的作用域，析构清理能够释放其持有资源。RAII不是承诺任何终止方式都一定运行析构函数：强制结束进程等情况不能按普通栈展开推断。析构过程也应避免向外传播异常，尤其在已有异常展开期间。

拥有关系要明确。指针和引用并不天然意味着拥有资源，非拥有观察者不应擅自释放资源。std::unique_ptr表达独占所有权，所有权可以移动；它不能像普通可复制值那样复制为两个独立拥有者。shared_ptr用于需要共享所有权的情形，也不能把它误当作消除所有生命周期问题的通用工具。

推演任务：为“获得资源、操作成功、操作失败”画出三条路径，并在每条路径上指出谁负责释放。若两个位置都打算释放同一资源，检查是否会重复释放；若没有位置负责释放，检查是否泄漏。复查点：拥有者是否唯一或共享机制是否明确，观察者是否可能超过拥有者寿命。

本节只提供RAII导学，不替代具体库类型的线程安全、关闭错误处理及平台句柄规则。''',[
 ('RAII管理资源的核心思路是什么？',['把资源所有权及释放责任绑定到对象生命周期','只在程序最后一行统一释放所有资源','把每个资源都声明为全局变量','依靠垃圾字符覆盖资源句柄'],'RAII利用对象的初始化和析构管理配对资源责任。'),
 ('局部RAII拥有者已成功构造，随后操作抛异常并正常进行栈展开，离开其作用域时通常会怎样？',['析构清理按拥有者约定释放资源','所有析构函数都自动失效','资源必须无条件泄漏','异常会自动把拥有者变成静态对象'],'在题设的正常栈展开条件下，对已构造自动对象执行析构；不推广到强制终止。'),
 ('需要表达动态对象的独占所有权，并把所有权交给另一个位置，哪种做法更合适？',['移动std::unique_ptr以转移所有权','复制unique_ptr以得到两个独占拥有者','让任意借用引用负责delete','把裸指针复制次数当作所有者数量'],'unique_ptr禁止复制，但可移动以转移独占所有权；借用引用不因此承担释放责任。')])]
result=[];all_prompts=set();counter=0
for sid,title,url,body,items in units:
    questions=[]
    for phase,(prompt,options,explanation) in zip(('diagnostic','practice','retest'),items):
        assert prompt not in all_prompts;all_prompts.add(prompt)
        rotation=counter%4;counter+=1
        order=list(range(rotation,4))+list(range(rotation))
        question={'phase':phase,'kind':'choice','prompt':prompt,'options':[options[i] for i in order],
                  'answer':order.index(0),'explanation':explanation,'skill_id':sid,'source_url':url}
        assert len(set(question['options']))==4 and question['options'][question['answer']]==options[0]
        questions.append(question)
    assert {q['phase'] for q in questions}=={'diagnostic','practice','retest'}
    result.append({'skill_id':sid,'title':title,'body':body,'body_sha256':hashlib.sha256(body.encode()).hexdigest(),
                   'source_url':url,'authorship':'assistant_original_draft','source_usage':'原创解释，来源仅作技术核对，非原文转载',
                   'status':'pending_human_review','publish_allowed':False,'questions':questions})
report={'course_id':'public-C06','date':'2026-12-08','language_baseline':'C++17及以后常见语义，需按学校课程版本复核',
        'units':result,'units_count':len(result),'questions_count':counter,'structural_validation':'passed',
        'content_accuracy_review_complete':False,'compiler_execution_performed':False,'formal_database_modified':False,
        'limitations':['导学草稿不等于完整课程教材','未调用云端模型出题','未通过编译运行验收','不得作为已发布诊断题或掌握度证据使用']}
(root/'output/cpp-first-teaching-drafts-20261208.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'units':len(result),'questions':counter,'structural_validation':'passed','published':False}))
