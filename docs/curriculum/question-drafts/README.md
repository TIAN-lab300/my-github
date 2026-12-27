# 知行练习题草稿

[B01-B06.json](B01-B06.json) 收录六批各 500 题，覆盖 37 门课程的 380 个知识点。单选 1138 题、填空 832 题、主观 1030 题。数据为 UTF-8 JSON 数组，独立于业务数据库。所有记录保留 draft 状态。

按 id 定位题目，按 course_id、skill_id 筛选。prompt 为题干，options 为选项，单选 answer 为 A 至 D，result 为对应选项。填空和主观题参见 answer 和 explanation。部分题目共用案例或属于参数变式，组卷前须复核。题干去空白后无完全重复，尚未全面进行语义去重和教师审核。

首批 500 题参考 [BIT-CS-Learning](https://github.com/Oldmemory1/BIT-CS-Learning/tree/9eaf0078c879974b6d742b816df203a86ac762dd) 的主题，另有 519 题提供笔记延伸阅读。其余题目由项目材料改编或新编。逐题来源见 source、url 和 source_note。首批知识点为近似匹配。题目不代表校方真题或正式评分标准。

文件包含参考答案，不宜作为保密考试题源。上传不会自动向学生发布题目。
