# 知行 1.2.8 · 编码实现与验收计划

[软件需求规格说明](02-2026-09-30-smart-learning-planner-requirements-spec.md) · [系统与业务流程设计](01-2026-09-30-smart-learning-planner-design.md) · [技术设计与数据接口](05-2026-10-20-smart-learning-planner-technical-design.md) · [编码实现与验收计划](implementation-plan-updated.md)

> 本版依据下载目录中的源码与随包数据修订。需求及验收步骤描述预期行为，源码核对不等于现场测试通过。[修订前四份原稿](original-four-docs.zip)

## 1. 代码定位与联调顺序

|需求|源码入口（相对 frontend/src 和 backend/app）|应保留的证据|
|---|---|---|
|R01|main.tsx → api/auth.py、api/classes.py|登录、退出、重新登录和越权响应|
|R02、R05|api/onboarding.py → api/professional.py、api/practice_pack.py|准备前后数量、候选状态、审核记录和回滚范围|
|R03、R04|offerings/SchoolLibrary.tsx、offerings/Report.tsx → api/school.py、api/course_offerings.py|学生与教师各自可见课程、课时进度及报告|
|R06|QuestionEditor.tsx、PublishTask.tsx → api/question_bank.py、api/tasks.py|候选与正式题区别、接收人、批阅前后反馈|
|R07、R08|api/goals.py → services/cloud_planning.py、services/planning_rules.py|目标版本、作答、候选、接受前后预约与异常记录|
|R09|QuickAI.tsx → api/quick_ai.py、api/ai_setup.py|模型配置、真实请求结果和失败原因，隐去密钥|
|R10|scripts/run.py（项目根目录）、api/deployment.py|代码来源、运行目录、迁移版本、备份和恢复结果|

## 2. 验收步骤

1. 在独立数据目录准备测试环境。核对依赖、构建前端后，再运行 python scripts/run.py --check。先确认数据目录，因为启动检查可能执行迁移。健康检查成功仅说明相应探针可用。
2. 管理员预览内置包，记录课程、课时及候选数量。选择一门课分别验证未发布、学生可选、教师可引用。复查已发布课程有新草稿时的系列计数。
3. 每种题型各取一条，分别验证编辑、驳回、批准和发布。按技术设计中的目标表核对结果。检查未发布题不能进入正式任务，独立测试教师手工创建的客观题。
4. 使用隔离班级测试接收人、迟交、客观评分和主观复核。交替登录两名学生，确认作答与反馈不串号。单独提交含主观题的多题任务，预期被拒绝。
5. 比较目标缺题与有题两种情况，测试诊断草稿、提交、重测、路径拒绝和接受。改变预算后复核旧候选。模拟断网与审查失败，分别记录错误码、可恢复范围和重复请求。
6. 在副本恢复备份，对比课程版本、任务、成绩与附件。源码运行、桌面安装和其他机器复装分别给出结论。

## 3. 本次静态核对

已分析 335 条路由声明。课程和课时联合匹配覆盖 380/380，未匹配题目 0 条，重复题目 ID 0 个。未对题干近似度、答案正确性、在线链接有效性或实际发布量作推断。

## 4. 自动化测试入口

以下是 backend/tests 下按文件名选取的回归入口。数量按源码中 test_ 函数定义统计，参数化执行数量可能不同。未执行这些用例，不能作为通过记录。

|文件|测试函数定义数|
|---|---|
|test_automatic_diagnosis_time.py|1|
|test_cloud_contracts.py|2|
|test_cloud_empty_plan.py|1|
|test_cloud_evidence.py|15|
|test_cloud_proxy_policy.py|1|
|test_cloud_source_scope.py|6|
|test_code_tasks.py|2|
|test_course_offerings.py|6|
|test_diagnostic_alignment.py|6|
|test_diagnostic_alignment_preview.py|3|
|test_diagnostic_candidate_cache.py|2|
|test_diagnostic_corrections.py|1|
|test_diagnostic_coverage.py|3|
|test_diagnostic_explanation_consistency.py|1|
|test_diagnostic_generation_preview.py|3|
|test_diagnostic_materials.py|4|
|test_diagnostic_preparations.py|4|
|test_diagnostic_quote_whitespace.py|2|
|test_diagnostic_reference_catalog.py|4|
|test_diagnostic_run.py|3|
|test_diagnostic_search_budget.py|3|
|test_initial_diagnosis_gap_guidance.py|2|
|test_initial_diagnostic_authorized_save.py|1|
|test_learning_reports.py|2|
|test_offering_guide.py|6|
|test_onboarding.py|3|
|test_ordinary_task_publication.py|1|
|test_practice_pack.py|3|
|test_prerequisite_maintenance.py|3|
|test_prerequisite_retest_failure.py|1|
|test_prerequisite_semantics.py|3|
|test_prerequisite_status.py|3|
|test_private_source_replan.py|3|
|test_public_diagnostic_alignment_flow.py|7|
|test_school_library.py|5|
|test_stage4_cloud.py|2|
|test_subjective_task_snapshot.py|2|
|test_task_publish_preview.py|1|
