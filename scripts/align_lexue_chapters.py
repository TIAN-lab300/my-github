"""Rebuild display chapters from identified Lexue lecture sequences."""
import json
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path('backend').resolve()))
from app.core.db import DATA, insert, one, rows, run, transaction, uid

# Lecture number, title, existing skill numbers. Missing skills are draft topics.
plans = {
 'C01': ('^0*(\\d+)-', [
 (7,'程序设计方法与C语言概述','1'),(8,'数据类型与运算规则','2'),(9,'顺序结构程序设计','3'),(10,'选择结构程序设计','4'),(11,'循环结构与应用','5'),(12,'数组与字符串','6'),(13,'函数与递归','7 8'),(14,'指针与内存','9 11'),(15,'结构体与联合体','10'),(16,'文件读写','12'),(17,'综合复习','')]),
 'C03': ('^(\\d+)\\s*[.、]?\\s*(?:绪论|线性表|栈|数组|树|图|查找|排序)',[
 (1,'绪论与算法复杂度','1'),(2,'线性表','2'),(3,'栈和队列','3 4'),(4,'数组和广义表',''),(5,'树和二叉树','6 7 8'),(6,'图','9 10 11'),(7,'查找','12'),(8,'排序','13')]),
 'C06': ('^(\\d+)-',[
 (1,'面向对象概述',''),(2,'对象的创建与使用','3'),(3,'C++语言基础','1'),(4,'函数重载与默认参数','2'),(5,'数据抽象',''),(6,'隐藏实现与访问控制','5'),(7,'初始化与清理','4'),(8,'常量',''),(9,'内联函数',''),(10,'名称控制',''),(11,'引用与复制构造',''),(12,'运算符重载','6'),(13,'动态对象创建与资源管理','12'),(14,'继承与组合','7'),(15,'多态与虚函数','8'),(16,'模板基础','9'),(17,'知识回顾','')]),
 'C08': ('^(?:第(\\d+)章|0*(\\d+)-)',[
 (1,'数据库系统引论','1'),(2,'数据模型','2'),(3,'关系数据库','3'),(4,'SQL','4 5'),(5,'查询处理与查询优化','10'),(6,'数据库安全性',''),(7,'数据库完整性','6'),(8,'数据库恢复技术','11 13'),(9,'并发控制','12'),(10,'关系数据库设计理论','9'),(11,'数据库设计','7 8')]),
 'C11': ('^\\d+ chpt(\\d+)',[
 (0,'课程概览',''),(1,'计算机网络引论','1'),(2,'物理层','2'),(3,'数据链路层','3'),(4,'介质访问控制与以太网','4'),(5,'网络层','5 6'),(6,'传输层','7 8'),(7,'应用层','9')]),
 'C12': ('^(\\d+)-',[
 (1,'程序设计语言与编译器概论','1'),(2,'词法分析','2 3'),(3,'语法分析与文法','4'),(4,'语法分析器','5 6'),(5,'语义分析与语法制导翻译','7 8'),(6,'中间表示与生成','9'),(7,'运行时环境',''),(8,'中间代码优化','10'),(9,'目标代码生成',''),(11,'课程复习','')]),
 'C19': ('^(\\d+)\\.',[
 (1,'人工智能概论','1'),(2,'机器学习','9'),(3,'人工神经网络',''),(4,'搜索与问题求解','2 3'),(5,'演化计算',''),(6,'群体智能',''),(7,'Nouvelle AI',''),(8,'课程总结','')]),
}
files=json.loads((DATA/'lexue-import/import-result.json').read_text(encoding='utf-8'))['files']
plans={f'public-{k}':value for k,value in plans.items()}
system={}
for f in files:
    if f['course_id']!='lexue-course-17141': continue
    m=re.match(r'^第(\d+)章\s+(.+?)\s+\d+-',f['filename'])
    if m:system[int(m[1])]=m[2]
if system:
    plans['lexue-course-17141']=(r'^第(\d+)章',[(n,t,'') for n,t in sorted(system.items())])

# Titles below were checked against the imported lecture filenames or opening slides.
plans.update({
    'public-C10': (r'^T(\d+)\.pdf$', [
        (0,'课程简介',''),(1,'操作系统概论','1'),
        (2,'进程管理','2 3'),(3,'进程并发控制与死锁','4 5'),
        (4,'存储器管理','6 7'),(5,'文件系统','8'),(6,'设备管理','9'),
        (7,'Linux进程管理',''),(8,'Linux存储器管理',''),
        (9,'Linux文件系统',''),(10,'Linux虚拟文件系统',''),
        (14,'Windows操作系统模型','10'),(15,'Windows进程与线程管理',''),
        (16,'Windows存储器管理',''),(17,'Windows文件系统',''),
    ]),
    'public-C04': (r'^(?:ch|A)(\d{1,2})(?=\.|习题|作业| 离散)', [
        (9,'代数系统','13'),(10,'群与环',''),(11,'格与布尔代数',''),
        (14,'图的基本概念','11'),(15,'欧拉图与哈密顿图',''),
        (16,'树','12'),(17,'平面图',''),(18,'覆盖、匹配与着色',''),
    ]),
    'lexue-course-18393': (r'^(\d{2})(?=\D)', [
        (1,'Vivado仿真',''),(2,'Verilog HDL',''),(3,'MIPS指令格式',''),
        (4,'基于Mars的MIPS汇编',''),(5,'CPU设计先导',''),
        (6,'IP封装',''),(7,'MIPS单周期CPU',''),(8,'硬件实验平台',''),
        (9,'Vivado综合与上板',''),(10,'MIPS流水线CPU',''),
        (11,'MIPS中断与异常',''),(12,'存储系统与Cache',''),
    ]),
})
# Include the focused lecture for chapter 10, whose filename starts with ch10.1.
# Keep unconfirmed early discrete-math chapters in the original materials area.

# These files establish topic coverage, but do not establish a full syllabus.
topic_files={
    'public-C09': {
        1:r'计算机系统概论',2:r'RISCV指令与仿真|RISCVGreenCard|riscv-spec',
        3:r'CPU设计先导|单周期CPU',
    },
    'public-C16': {
        1:r'排序与时间复杂度',2:r'文件操作、排序',3:r'GraphBFS',
        4:r'搜索算法DFS',5:r'动态规划',6:r'背包九讲',
        7:r'c\+\+STL速成',8:r'一起找Bug',
    },
}
plans.update({
    'public-C09': (r'(?!)', [
        (1,'计算机系统概论',''),(2,'RISC-V指令与仿真','2'),
        (3,'单周期CPU设计','3 4'),
    ]),
    'public-C16': (r'(?!)', [
        (1,'排序与时间复杂度','8'),(2,'文件操作与排序',''),
        (3,'图搜索BFS',''),(4,'深度优先搜索DFS',''),
        (5,'动态规划',''),(6,'背包问题',''),(7,'C++标准模板库',''),
        (8,'调试与定位','6'),
    ]),
})

backup=DATA/('before-lexue-chapter-layout-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.db')
with sqlite3.connect(DATA/'zhixing.db') as src, sqlite3.connect(backup) as dst:
    src.backup(dst)
with transaction() as db:
    for cid,(pattern,lectures) in plans.items():
        if not one(db,'SELECT id FROM curriculum_catalog_courses WHERE id=:c',c=cid):
            continue
        current=rows(db,'SELECT id FROM curriculum_catalog_skills WHERE course_id=:c ORDER BY id',c=cid)
        pending={r['id'] for r in current if '-LX-' not in r['id']}
        for pos,(number,title,ids) in enumerate(lectures,1):
            chapter=f'{cid}-LX-CH{number:02}'
            if not one(db,'SELECT id FROM learning_chapters WHERE id=:i',i=chapter):
                insert(db,'learning_chapters',id=chapter,course_id=cid,title=title,position=200+pos)
            skill_ids=[f'{cid}-K{int(n):03}' for n in ids.split()]
            if not skill_ids:
                sid=f'{cid}-LX-K{number:02}'
                if not one(db,'SELECT id FROM curriculum_catalog_skills WHERE id=:i',i=sid):
                    insert(db,'curriculum_catalog_skills',id=sid,course_id=cid,name=title,status='pending_syllabus_review')
                skill_ids=[sid]
            for sid in skill_ids:
                run(db,'INSERT INTO learning_skill_chapters(skill_id,chapter_id,course_id) VALUES (:s,:h,:c) ON CONFLICT(skill_id) DO UPDATE SET chapter_id=excluded.chapter_id',s=sid,h=chapter,c=cid)
                pending.discard(sid)
            for f in files:
                if f['course_id']!=cid:continue
                match=re.match(pattern,f['filename'],re.I)
                if cid=='public-C01':
                    # The variants use different lecture numbers for several topics.
                    topics={7:r'C语言概述',8:r'数据类型|运算规则',9:r'顺序结构',10:r'选择结构|分支结构',11:r'循环',12:r'数组|字符串',13:r'函数|递归',14:r'指针',15:r'结构体|联合体|结构[（(.-]',16:r'文件',17:r'期末复习'}
                    if not re.search(topics[number],f['filename'],re.I):continue
                elif cid in topic_files:
                    if not re.search(topic_files[cid][number],f['filename'],re.I):continue
                elif not match or int(next(x for x in match.groups() if x))!=number:continue
                if one(db,'SELECT id FROM learning_material_links WHERE resource_version_id=:v AND skill_id IN (SELECT skill_id FROM learning_skill_chapters WHERE chapter_id=:h)',v=f['version_id'],h=chapter):continue
                insert(db,'learning_material_links',id=uid(),course_id=cid,skill_id=skill_ids[0],resource_id=f['resource_id'],resource_version_id=f['version_id'],locator='乐学原文件讲次：'+f['filename']+'；按讲次归档')
        if pending:
            chapter=f'{cid}-LX-SUPPLEMENT'
            if not one(db,'SELECT id FROM learning_chapters WHERE id=:i',i=chapter):
                insert(db,'learning_chapters',id=chapter,course_id=cid,title='补充知识点',position=299)
            for sid in sorted(pending):
                run(db,'INSERT INTO learning_skill_chapters(skill_id,chapter_id,course_id) VALUES (:s,:h,:c) ON CONFLICT(skill_id) DO UPDATE SET chapter_id=excluded.chapter_id',s=sid,h=chapter,c=cid)
        # Keep empty legacy chapter rows and relation history in the database.
        print(cid,len(lectures)+bool(pending))
