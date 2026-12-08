"""Preserve original drafts/reviews and replace eight flagged draft items."""
import json,os
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
package_path=root/'output/cpp-complete-teaching-drafts-20261208.json';package=json.loads(package_path.read_text(encoding='utf-8'))
manifest_path=root/'output/cpp-teaching-draft-import-20261208.json';manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
review_path=root/'output/cpp-teaching-review-20261208.json';reviews=json.loads(review_path.read_text(encoding='utf-8'))
changes={
'public-C06-K001:practice':('在C++17的普通函数体中执行int x=2; int& r=x; r=5;。执行后x的值为多少？',['5','2','7','0'],'r绑定x，是x的非const左值引用。r=5将5赋给x，所以x最终为5，而不是原值2；这里没有初始化失败或其他操作。'),
'public-C06-K002:practice':('C++17中，同一作用域可见的f只有两个普通非模板重载void f(int)和void f(double)，无其他同名候选。调用f(3.0)会选择哪个？',['f(double)','f(int)','因两个候选而必定二义性','没有可行候选'],'3.0是double字面量。f(double)是精确匹配，f(int)需要浮点到整数转换，因而选择f(double)；两个候选不必然导致二义性，选择也不取决于声明顺序。'),
'public-C06-K004:diagnostic':('一个C++类要求对象对外可用时满足类不变量。其构造函数正常完成时，主要应保证什么？',['对象已建立可用状态及该类不变量','只分配对象存储即可，不必初始化成员','允许对象以任意无效状态对外使用，统一由调用者修复','把所有资源句柄设为零就能满足任何类的不变量'],'正常构造完成应建立类不变量和可用状态。仅有存储不等于正确初始化；调用者不应承担修复任意无效对象的默认责任；某类要求的有效句柄也不必是零。'),
'public-C06-K007:retest':('C++17中struct Base{int b=1;}; struct Derived:Base{int d=2;}; 执行Derived source; Base target=source;后，target是什么？',['一个独立Base对象，保留复制的基类部分，不具有Derived的d成员','动态类型自动变为Derived并带有d成员','自动成为指向source的引用','把原来的Base类定义永久增加一个d成员'],'target按值初始化为Base对象，只保留被复制的基类部分，这就是对象切片。它没有变成引用，也未改变类定义；source对象的生命周期不因这次复制而自动结束。'),
'public-C06-K008:practice':('C++17中，在派生类成员函数声明上写override，主要带来哪种保证？',['编译期检查该函数确实覆写基类虚函数，不满足覆写条件时报错','即使参数列表不同，也强制当成同一虚函数的覆写','仅在运行时比较函数名称，不做编译期检查','把基类的所有非虚函数自动改为虚函数'],'override要求该声明实际覆写基类虚函数，参数及相关限定等必须满足覆写规则；否则程序不合法。它不强行合并不同签名，也不改变其他函数的虚属性。'),
'public-C06-K008:retest':('C++17中，Base有公开非虚析构，Derived公开继承Base。需使Base* p=new Derived; delete p;成为正确的多态删除，哪项修改合适？',['让Base析构为可访问的virtual析构','只把Derived析构声明为virtual，Base析构仍非虚','只把Base析构改成protected，仍在普通main中执行delete p','只给Base增加另一个虚成员函数，Base析构仍非虚'],'通过Base指针删除Derived对象，需要正确的基类虚析构设计。仅使Derived析构为虚不改变Base析构的非虚属性；protected会使普通main的删除访问不合法；其他虚成员函数也不会自动令Base析构成为虚函数。'),
'public-C06-K009:practice':('C++17中定义template<class T> T twice(T x){return x+x;}。只检查函数体对选定类型T的要求，不讨论其他重载或SFINAE，哪项最相关？',['x+x对T是否有效，且结果能按返回T的规则使用','T的名称是否恰好只有一个字符','调用时对象是否必须用new创建','定义所在文件是否必须叫main.cpp'],'函数体执行x+x并返回T，因此需要相应加法表达式和返回使用合法。类型名称长度、对象在堆还是栈上以及文件是否叫main.cpp，不是这里函数体要求的操作约束。'),
'public-C06-K011:retest':('C++17中std::vector<int> v;刚创建且为空。以下哪项可以安全检查是否为空，而不访问不存在的元素？',['v.empty()','*v.begin()','v[0]','v.front()'],'v.empty()检查容器是否为空，不解引用元素。此时begin()==end()，不能解引用begin；空容器也没有可由下标0或front读取的元素。')}
revision_path=root/'output/cpp-draft-revisions-20261208.json';revision=json.loads(revision_path.read_text(encoding='utf-8')) if revision_path.exists() else {'changes':[],'published':False}
def save():
    for path,value in ((package_path,package),(manifest_path,manifest),(review_path,reviews),(revision_path,revision)):
        path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
with httpx.Client(base_url='http://127.0.0.1:8000/api/v1',trust_env=False,timeout=30) as client:
    response=client.post('/auth/login',json={'username':'admin','password':os.environ['ZHIXING_ACCEPTANCE_PASSWORD']});response.raise_for_status()
    try:
        for key,(prompt,options,explanation) in changes.items():
            if any(c['key']==key for c in revision['changes']):continue
            old=manifest['questions'][key]['version_id'];old_review=reviews['reviews'].get(key)
            assert old_review and old_review['status']=='failed'
            sid,phase=key.split(':');unit=next(u for u in package['units'] if u['skill_id']==sid)
            original=next(q for q in unit['questions'] if q['phase']==phase)
            index=len(revision['changes'])%4;order=list(range(index,4))+list(range(index))
            updated={**original,'prompt':prompt,'options':[options[i] for i in order],'answer':order.index(0),'explanation':explanation}
            source='cpp-draft-20261208-r2；AI原创修订待审核；旧草稿 '+old+'；参考 '+unit['source_url']
            response=client.post('/learning/questions',json={'course_id':'public-C06',**{k:updated[k] for k in ('skill_id','phase','kind','prompt','options','answer','explanation')},'source':source});response.raise_for_status();new=response.json()['id']
            revision['changes'].append({'key':key,'old_version_id':old,'new_version_id':new,'old_question':original,'new_question':updated,'original_review':old_review,'old_disabled':False});save()
            response=client.post('/learning/questions/'+old+'/disable');response.raise_for_status()
            revision['changes'][-1]['old_disabled']=True
            unit['questions']=[updated if q['phase']==phase else q for q in unit['questions']]
            manifest['questions'][key]={'version_id':new,'status':'draft','supersedes_version_id':old}
            reviews.setdefault('revision_review_history',[]).append({'key':key,**old_review})
            del reviews['reviews'][key];save()
    finally:client.post('/auth/logout')
print(json.dumps({'revised_drafts':len(revision['changes']),'published':False,'prior_reviews_preserved':True}))
