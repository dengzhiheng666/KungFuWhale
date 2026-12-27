# -*- coding: utf-8 -*-
"""Built-in Video Studio blueprints and seed stories.

Blueprints are data, not code paths: the same outline structure drives every
video type/course. Each built-in is read-only; editing creates a custom copy.
"""
from __future__ import annotations

import copy


SUBJECT_LABELS = {
    "chinese": {"en": "Chinese", "zh": "语文"},
    "english": {"en": "English", "zh": "英语"},
    "math": {"en": "Math", "zh": "数学"},
    "science": {"en": "Science", "zh": "科学"},
    "general": {"en": "General", "zh": "通用"},
}


COMMON_RULES = [
    "Keep character names, ages, clothing and room layout unchanged across shots that use the same cast.",
    "Every shot prompt must explicitly state the aspect ratio, shot size, camera movement, lighting and continuity.",
    "Render formulas, character strokes and labels as deterministic graphics; do not rely on a video model to spell them.",
    "Generate voice-over from measured speech durations before locking the timeline.",
    "Mention uncertainty honestly: use 'one common explanation is…' where scholars disagree.",
    "Ask the user before any paid rerun; keep all unaffected shots and takes untouched.",
]


def _q(id_, en, zh, kind="text", options=None, placeholder=None, required=True):
    item = {"id": id_, "type": kind, "required": required,
            "label": {"en": en, "zh": zh}}
    if options:
        item["options"] = options
    if placeholder:
        item["placeholder"] = placeholder
    return item


BASE_QUESTIONS = [
    _q("topic", "What should this lesson teach?", "这节课要讲什么？", placeholder="e.g. 医 · the story of a Chinese character"),
    _q("grade", "Learner level", "适用学段", "select",
       ["小学低年级", "小学高年级", "初中", "高中"]),
    _q("language", "Output language", "成片语言", "select",
       [{"value": "zh-CN", "label": "中文（普通话）"}, {"value": "en", "label": "English"}]),
    _q("duration_sec", "Target duration (seconds)", "目标时长（秒）", "number"),
    _q("objectives", "Learning goals", "学习目标", placeholder="What should the learner be able to explain afterwards?"),
    _q("style", "Look and feel", "风格与氛围", placeholder="e.g. warm cinematic family film, natural light"),
    _q("must_include", "Must include", "必须包含", required=False,
       placeholder="Facts, examples, sound cues, brand elements…"),
    _q("source_notes", "Source notes / fact-check material", "参考资料与事实核对", required=False,
       placeholder="Paste outline, textbook notes or links. Leave blank to draft and fact-check later."),
]


CHINESE_SPEC = {
    "subject": "chinese",
    "kind": "character_story",
    "icon": "字",
    "title": {"en": "Chinese Character Story · 90s family lesson", "zh": "汉字里的故事 · 90秒亲子识字课"},
    "subtitle": {"en": "A warm family micro-lesson about one character's origin and evolution.",
                 "zh": "用一个温暖的家庭小故事，讲清一个汉字的来处与变化。"},
    "description": {"en": "Story-first Chinese language lesson. Includes family dialogue, whiteboard writing, three voices and careful etymology notes.",
                    "zh": "故事驱动的小学语文微课：家庭对话、白板书写、三种人声，并提示字源讲解要留有余地。"},
    "tags": ["汉字", "亲子", "识字", "90秒", "character story"],
    "defaults": {
        "topic": "医", "grade": "小学高年级", "language": "zh-CN", "duration_sec": 90,
        "objectives": "能说出「医」的繁体「醫」与简体「医」的主要联系，并能辨认「酉」「矢」「匚」的字形线索。",
        "style": "明亮温暖的家庭客厅，午后自然光，电影感但亲切；孩子可被真人的照片参考替换。",
        "must_include": "3岁女儿读绘本并提问；1岁儿子在旁边玩耍微笑；爸爸在白板上边讲边写；白板笔书写声；结尾女儿开心、儿子微笑。",
        "source_notes": "字源采用常见解释，使用「一种常见的解释是」等留有余地的表达；成片前由人核对。",
    },
    "format_defaults": {"width": 1920, "height": 1080, "fps": 30},
    "default_cast": [
        {"id": "father", "name": {"en": "Dad", "zh": "爸爸"}, "role": {"en": "The explainer", "zh": "讲解者"},
         "description": {"en": "A warm, patient father in his mid-thirties; soft sweater; kneels to the children's eye level.",
                          "zh": "三十多岁的爸爸，温和有耐心，穿柔软针织衫，会蹲下来和孩子平视。"},
         "voice_id": "Chinese (Mandarin)_Sincere_Adult",
         "voice_style": {"en": "Warm, unhurried Mandarin; conversational rather than lecturing.", "zh": "温暖沉稳的普通话，像睡前聊天，不像背稿。"},
         "photo_suggested": True},
        {"id": "daughter", "name": {"en": "Daughter", "zh": "女儿"}, "role": {"en": "The curious reader", "zh": "提问的小读者"},
         "description": {"en": "A cute three-year-old girl with bright eyes, holding a picture book in a sunlit family room.",
                          "zh": "三岁左右的可爱女孩，眼睛亮亮的，抱着绘本坐在明亮的客厅里。"},
         "voice_id": "Chinese (Mandarin)_Warm_Girl",
         "voice_style": {"en": "Clear, curious, naturally childlike without exaggerated baby talk.", "zh": "清亮好奇的童声，自然可爱，不刻意装嫩。"},
         "photo_suggested": True},
        {"id": "son", "name": {"en": "Little brother", "zh": "儿子"}, "role": {"en": "The smiling one-year-old", "zh": "爱笑的小听众"},
         "description": {"en": "A cheerful one-year-old boy playing beside his sister on a soft rug; he mostly smiles and babbles.",
                          "zh": "一岁左右的爱笑男孩，在地毯上玩玩具，主要用笑声和短音节回应。"},
         "voice_id": "Chinese (Mandarin)_Cute_Spirit",
         "voice_style": {"en": "A tiny, playful imagined coo and giggle — short sounds only, never full sentences.", "zh": "软萌的想象童声，只说「呀」「咯咯」这样的短音节，不说完整句子。"},
         "photo_suggested": True},
    ],
    "outline": [
        {
            "key": "question", "duration": 8, "cast": ["father", "daughter", "son"],
            "title": {"zh": "绘本上的小问号", "en": "A question in the picture book"},
            "purpose": {"zh": "用生活瞬间抛出问题：这个字是什么？", "en": "Open with a real family moment and the child's question."},
            "visual": {"zh": "明亮温暖的客厅，午后阳光从纱帘透进来。3岁女儿坐在地毯上看绘本，1岁儿子在旁边玩积木、咯咯笑。镜头轻推，女儿指着书页上一个大大的「医」字，仰头看向爸爸。",
                       "en": "A bright, warm family living room in soft afternoon light. The three-year-old daughter sits on a rug reading a picture book; her one-year-old brother plays beside her and giggles. The camera eases in as she points at the large character 医 on the page and looks up at Dad."},
            "lines_zh": [{"cast": "daughter", "text": "爸爸，这个字是什么呀？"}],
            "lines_en": [{"cast": "daughter", "text": "Daddy, what is this character?"}],
            "on_screen": {"zh": "医", "en": "医"},
            "sfx": "", "teaching_note": {"zh": "不急着给答案，先让观众和女儿一起好奇。", "en": "Don't answer yet — let the question breathe."},
        },
        {
            "key": "invitation", "duration": 12, "cast": ["father", "daughter"],
            "title": {"zh": "一起去看看", "en": "Let's find out together"},
            "purpose": {"zh": "爸爸不直接说教，而是邀请女儿一起观察字形。", "en": "Dad invites her to look at the character together."},
            "visual": {"zh": "爸爸放下手里的书，坐到女儿身边，和她一起看绘本；女儿认真点头，弟弟从旁边探头。温暖的中近景，两个人都看得到书页。",
                       "en": "Dad puts his book down, sits beside his daughter and looks at the picture book with her. She nods attentively; her little brother peeks in from the side. Warm medium close-up, both faces and the page visible."},
            "lines_zh": [{"cast": "father", "text": "这个字可不简单，它藏着古人的生活。我们一起看看它是怎么来的，好不好？"},
                         {"cast": "daughter", "text": "好！"}],
            "lines_en": [{"cast": "father", "text": "This character is special. It holds a story about how ancient people lived. Shall we find out where it came from?"},
                         {"cast": "daughter", "text": "Yes!"}],
            "on_screen": {"zh": "医 · 从哪里来？", "en": "医 · Where did it come from?"},
            "sfx": "", "teaching_note": {"zh": "明确故事任务：追溯字形，而不是背笔画。", "en": "Set the question: trace the character, not memorise strokes."},
        },
        {
            "key": "origin", "duration": 20, "cast": ["father", "daughter"],
            "title": {"zh": "古字里的酒坛", "en": "The wine jar inside the old character"},
            "purpose": {"zh": "展示繁体「醫」并认识「酉」；对字源解释保持谨慎。", "en": "Introduce traditional 醫 and its 酉 component with careful wording."},
            "visual": {"zh": "生活化图解动画：画面一侧出现繁体「醫」，下方「酉」轻轻亮起，旁边叠化出一只古代酒坛的线描图；镜头最后回到爸爸指向屏幕/图卡的画面。孩子在看，弟弟在旁边好奇张望。",
                       "en": "A clean infographic animation appears beside Dad: traditional 醫, with its lower 酉 softly highlighted, then a line drawing of an ancient wine jar. Cut back to Dad pointing at the card while the children watch."},
            "lines_zh": [{"cast": "father", "text": "古代医生写的「醫」比较繁复。你看下面这个「酉」，它像一只酒坛。一种常见的解释是：古人发现酒可以帮助清洁伤口，所以把「酉」放进了这个字里。"},
                         {"cast": "daughter", "text": "原来酒坛也藏在字里呀！"}],
            "lines_en": [{"cast": "father", "text": "The old form of the character was 醫. Look at its lower part, 酉: it looks like an ancient wine jar. One common explanation is that people noticed wine could help clean wounds, so the jar became part of the character."},
                         {"cast": "daughter", "text": "There is a wine jar hiding in the character!"}],
            "on_screen": {"zh": "醫 → 殹 + 酉（酒坛）", "en": "醫 → 殹 + 酉 (wine jar)"},
            "sfx": "soft_chime", "teaching_note": {"zh": "字幕保留问句语气；口播用「一种常见的解释是」，避免把有争议的字源讲成唯一答案。", "en": "Keep the 'one common explanation' hedge in both voice and captions."},
        },
        {
            "key": "whiteboard", "duration": 22, "cast": ["father", "daughter"],
            "title": {"zh": "白板上的变化", "en": "From old form to today's form"},
            "purpose": {"zh": "借白板演画看清「醫」到「医」的变化，以及简体「医」中「匚」和「矢」的线索。", "en": "Use a whiteboard to connect 醫 with simplified 医 and notice 匚 + 矢."},
            "visual": {"zh": "爸爸在客厅的小白板前，用黑色白板笔从左到右写下「醫」，再写出今天的「医」，用箭头连接，并圈出「匚」和「矢」。白板笔在板面书写的近景特写可穿插，笔迹清晰但不要求模型生成文字——字形图形后期叠加。女儿凑近看，弟弟在旁边拍手。",
                       "en": "Dad stands at a small whiteboard and writes 醫 on the left, an arrow, then simplified 医 on the right; he circles 匚 and 矢. Intercut a close-up of the marker writing. Keep the actual glyphs as crisp graphic overlays, not model-drawn marks. The daughter leans in; her brother claps nearby."},
            "lines_zh": [{"cast": "father", "text": "后来，人们把笔画繁多的「醫」简化成今天的「医」。今天我们写的「医」，外面是「匚」，里面是「矢」。这个「医」在古代原本指装弓箭的袋子，后来被借用来表示医治的「医」。"},
                         {"cast": "daughter", "text": "所以「矢」原来是一支箭！我记住啦。"},
                         {"cast": "son", "text": "呀！咯咯。"}],
            "lines_en": [{"cast": "father", "text": "Over time, the many strokes of 醫 were simplified to 医. Today's 医 has 匚 around 矢. In ancient texts, 医 originally named a container for arrows; it was later borrowed to mean healing."},
                         {"cast": "daughter", "text": "So 矢 is an arrow! I can remember that."},
                         {"cast": "son", "text": "Yah! Hee-hee."}],
            "on_screen": {"zh": "醫 → 医　｜　匚 + 矢（箭）", "en": "醫 → 医　｜　匚 + 矢 (arrow)"},
            "sfx": "marker_scribble", "teaching_note": {"zh": "这里有一个重要区分：繁体「醫」与简体「医」不是简单的笔画删减；「医」本是古字，后来被借用为简化字。白板书写声只在写字动作出现时使用。", "en": "Important distinction: simplified 医 is an older character reused for 醫, not just strokes deleted from 醫. Use the marker sound only while writing."},
        },
        {
            "key": "retell", "duration": 20, "cast": ["father", "daughter", "son"],
            "title": {"zh": "换我当小老师", "en": "The little teacher retells it"},
            "purpose": {"zh": "让女儿用自己的话复述，完成一次主动学习；全家给出温暖反馈。", "en": "The daughter retells the story in her own words and gets warm feedback."},
            "visual": {"zh": "女儿站在小白板旁，用小手指着「醫」和「医」，开心地复述；爸爸坐在地毯上笑着鼓掌，弟弟也在旁边拍手大笑。最后女儿扑进爸爸怀里，弟弟抱着玩具笑。镜头保持温暖的家庭合影式构图。",
                       "en": "The daughter stands by the whiteboard, pointing happily at 醫 and 医 as she retells the story. Dad sits on the rug, smiling and clapping; her little brother claps and laughs beside them. She hugs Dad while the brother hugs his toy. End on a warm family tableau."},
            "lines_zh": [{"cast": "daughter", "text": "我记住啦！繁体「醫」下面有酒坛「酉」，今天的「医」里有「匚」和「矢」，像一个小箭袋。每个汉字都有自己的故事！"},
                         {"cast": "father", "text": "讲得真好。每一个汉字，都像一扇小窗户，藏着古人的生活。下次我们再一起找找，好不好？"},
                         {"cast": "son", "text": "咯咯，呀！"}],
            "lines_en": [{"cast": "daughter", "text": "I remember! Old 醫 has the wine jar 酉 below, and today's 医 has 匚 and 矢, like a little arrow bag. Every character has a story!"},
                         {"cast": "father", "text": "Beautifully told. Every character is a tiny window into how people lived. Shall we discover another one next time?"},
                         {"cast": "son", "text": "Hee-hee, yay!"}],
            "on_screen": {"zh": "汉字里，藏着生活。", "en": "A character holds a world of stories."},
            "sfx": "soft_chime", "teaching_note": {"zh": "结尾把「医」的构形与生活经验联系起来，不讲未经核实的年代或书证。", "en": "Connect the form to lived experience; avoid unverified dates or quotations."},
        },
    ],
    "accuracy_checklist": [
        "Traditional 醫 is written with 殹 above and 酉 below; 酉 is commonly explained as a wine jar linked to wine's use in wound care.",
        "Simplified 医 is also an ancient character (historically associated with an arrow container); it was reused as the simplified form of 醫.",
        "Do not claim the simplified form was invented in a specific year or by one named person without a cited source.",
        "Keep wording like 'one common explanation is…' where etymologists disagree.",
    ],
    "music": {"direction": "Warm acoustic piano, soft marimba and light strings; gentle, curious, never distracting under speech.", "volume": 0.10},
    "prompt_guide": [
        "Photorealistic, warm natural light, soft pastel home interior, cinematic but unforced; consistent faces, clothing, room layout and props.",
        "Daughter: about 3 years old, curious, holding a picture book. Son: about 1 year old, cheerful, playing nearby. Dad: mid-30s, patient, warm casual sweater.",
        "Do not ask the video model to render Chinese writing: overlay 醫 / 医 / 酉 / 矢 / 匚 as deterministic vector text.",
        "Whiteboard writing needs a realistic marker-on-board sound timed to hand motion; keep dialogue clear on top.",
    ],
    "historical_note": "The built-in 医 script uses cautious mainstream explanations. Treat it as a reviewed draft, not an authoritative philology source.",
}


# Production-ready 90-second version of the 医 story: eight shots, each within
# MiniMax H3's single-clip duration window, with three distinct voices.
CHINESE_SPEC["outline"] = [
    {
        "key": "question", "duration": 9, "cast": ["father", "daughter", "son"],
        "title": {"zh": "绘本上的小问号", "en": "A question in the picture book"},
        "purpose": {"zh": "在明亮温暖的家庭客厅里，让 3 岁女儿自然地问出「医」是什么。", "en": "Open with a warm family moment and the daughter's question."},
        "visual": {"zh": "明亮温暖的客厅，午后阳光透过纱帘。3 岁女儿坐在柔软地毯上看绘本，1 岁儿子在旁边玩积木、咯咯笑。镜头缓慢推近，女儿用手指着书页上的大字「医」，抬头看向爸爸。",
                   "en": "A bright, warm family living room in soft afternoon light. The three-year-old daughter sits on a rug reading a picture book; her one-year-old brother plays beside her with blocks and giggles. The camera slowly pushes in as she points at the large character 医 on the page and looks up at Dad."},
        "lines_zh": [{"cast": "daughter", "text": "爸爸，这个字是什么呀？"}, {"cast": "son", "text": "呀！咯咯。"}],
        "lines_en": [{"cast": "daughter", "text": "Daddy, what is this character?"}, {"cast": "son", "text": "Yah! Hee-hee."}],
        "on_screen": {"zh": "医", "en": "医"}, "sfx": "",
        "teaching_note": {"zh": "先不急着给答案，让观众和女儿一起好奇。", "en": "Don't answer yet — let the question breathe."},
    },
    {
        "key": "invitation", "duration": 8, "cast": ["father", "daughter"],
        "title": {"zh": "一起去看看", "en": "Let's find out together"},
        "purpose": {"zh": "爸爸不直接说教，而是邀请女儿一起观察字形，明确故事任务。", "en": "Dad invites her to look at the character together."},
        "visual": {"zh": "爸爸放下手里的书，坐到女儿身边一起看绘本；女儿认真点头，弟弟从旁边探头。温暖中近景，两个人与书页都在画面里，光线和客厅陈设与上一镜一致。",
                   "en": "Dad puts his book down and sits beside his daughter to look at the picture book. She nods attentively; her little brother peeks in. Warm medium close-up, both faces and the page visible, matching the room and light of the previous shot."},
        "lines_zh": [{"cast": "father", "text": "这个字可不简单，它藏着古人的生活。我们一起看看它是怎么来的，好不好？"}, {"cast": "daughter", "text": "好！"}],
        "lines_en": [{"cast": "father", "text": "This character is special. It holds a story about how ancient people lived. Shall we find out where it came from?"}, {"cast": "daughter", "text": "Yes!"}],
        "on_screen": {"zh": "医 · 从哪里来？", "en": "医 · Where did it come from?"}, "sfx": "",
        "teaching_note": {"zh": "用邀请代替灌输，让孩子成为共同探索者。", "en": "Invite the child to explore, rather than lecture."},
    },
    {
        "key": "old-form", "duration": 11, "cast": ["father", "daughter"],
        "title": {"zh": "古字里的酒坛", "en": "The wine jar in the old form"},
        "purpose": {"zh": "展示繁体「醫」，认识下方的「酉」像一只酒坛。", "en": "Introduce traditional 醫 and recognise 酉 as a wine jar."},
        "visual": {"zh": "生活化图解动画：透明讲解卡在爸爸身旁展开，画面出现清晰的繁体「醫」，下方的「酉」轻轻亮起，再叠化成一只古代酒坛的线描图。镜头回到爸爸指向图卡、女儿凑近看的样子，弟弟在旁边好奇张望。",
                   "en": "A clean infographic card unfolds beside Dad: traditional 醫, with its lower 酉 softly highlighted, then dissolving into a line drawing of an ancient wine jar. Cut back to Dad pointing at the card while the daughter leans in and her brother peeks curiously."},
        "lines_zh": [{"cast": "father", "text": "古代医生写的「醫」比较繁复。你看下面这个「酉」，它像一只酒坛。"}],
        "lines_en": [{"cast": "father", "text": "The old form of the character was 醫. Look at its lower part, 酉 — it looks like an ancient wine jar."}],
        "on_screen": {"zh": "醫 → 殹 + 酉（酒坛）", "en": "醫 → 殹 + 酉 (wine jar)"}, "sfx": "soft_chime",
        "teaching_note": {"zh": "「醫」是繁体字形；用字卡或矢量图层展示，不让视频模型直接写汉字。", "en": "Show 醫 as a vector overlay; do not ask the video model to generate the glyph."},
    },
    {
        "key": "jar-reason", "duration": 12, "cast": ["father", "daughter"],
        "title": {"zh": "酒坛为什么藏在字里", "en": "Why is a wine jar in the character?"},
        "purpose": {"zh": "用「一种常见的解释」说明「酉」与古人用酒辅助疗伤的关联，保留学术审慎。", "en": "Explain the wine-jar clue with careful wording and a curiosity spark from the daughter."},
        "visual": {"zh": "古代生活示意图画风温暖而克制：一只陶制酒坛、干净的布和清水，父亲在画外指向图解，女儿睁大眼睛听。画面回到父女俩的中近景，爸爸语气温和、不夸张。",
                   "en": "A warm, restrained illustrative vignette of an ancient clay wine jar, a clean cloth and water; Dad gestures toward the diagram off-screen while the daughter listens wide-eyed. Cut back to their warm medium close-up."},
        "lines_zh": [{"cast": "father", "text": "一种常见的解释是：古人发现酒可以帮助清洁伤口，所以把「酉」放进了这个字里。"}, {"cast": "daughter", "text": "原来酒坛也藏在字里呀！"}],
        "lines_en": [{"cast": "father", "text": "One common explanation is that people noticed wine could help clean wounds, so the wine jar found a place inside the character."}, {"cast": "daughter", "text": "There is a wine jar hiding in the character!"}],
        "on_screen": {"zh": "一种常见的解释：酉（酒坛）· 酒与清洁伤口", "en": "One common explanation: 酉 (wine jar) · wine and wound care"}, "sfx": "",
        "teaching_note": {"zh": "口播和字幕都保留「一种常见的解释是」；不要把有争议的字源讲成唯一科学结论，也不添加未经核实的年代。", "en": "Keep the 'one common explanation' hedge in voice and captions; avoid unverified dates or absolute claims."},
    },
    {
        "key": "whiteboard", "duration": 14, "cast": ["father", "daughter"],
        "title": {"zh": "白板上的变化：从醫到医", "en": "Whiteboard: from 醫 to 医"},
        "purpose": {"zh": "在客厅小白板上展示繁体「醫」到简体「医」的变化，认识外框「匚」和里面的「矢」。", "en": "Use the whiteboard to show the move from 醫 to 医 and identify 匚 and 矢."},
        "visual": {"zh": "爸爸站在客厅里的小白板左侧，用黑色白板笔书写；镜头先给白板和手的近景，再带到女儿仰头认真看。白板上的字与笔迹以清晰的矢量字形在后期叠加，视频生成部分只负责爸爸的手势、白板环境和认真书写的动作，不要求模型写出可读汉字。",
                   "en": "Dad stands at a small whiteboard in the living room, writing with a black marker. Start on a close shot of the board and hand, then include the daughter watching attentively. The actual 醫 → 医 glyphs and strokes are composited as crisp vector graphics later; the generated footage only supplies the gesture, board and room."},
        "lines_zh": [{"cast": "father", "text": "后来，人们把笔画繁多的「醫」简化成了今天的「医」。今天我们写的「医」，外面是「匚」，里面是「矢」。"}],
        "lines_en": [{"cast": "father", "text": "Over time, the many strokes of 醫 were simplified into today's 医. Today we write 医 with 匚 around the outside and 矢 inside."}],
        "on_screen": {"zh": "醫 → 医　｜　匚 + 矢", "en": "醫 → 医　｜　匚 + 矢"}, "sfx": "marker_scribble",
        "teaching_note": {"zh": "白板笔声只覆盖实际书写动作的 2–3 秒，音量压低，让人声始终清楚。", "en": "Let the marker sound follow the actual writing action for 2–3 seconds at low level so speech stays clear."},
    },
    {
        "key": "arrow-bag", "duration": 12, "cast": ["father", "daughter", "son"],
        "title": {"zh": "箭袋的秘密", "en": "The secret of the arrow bag"},
        "purpose": {"zh": "解释今天的「医」原本是装弓箭的袋子，后来被借用表示医治；女儿复述「矢」是箭。", "en": "Explain that 医 was an older character for an arrow container and was later borrowed for healing; let the daughter connect 矢 to arrow."},
        "visual": {"zh": "爸爸在白板上圈出「矢」字的位置，笑着点头；女儿伸出小手指着白板，眼睛亮起来；弟弟在旁边的地毯上拍手咯咯笑。切换两个温暖的中近景和女儿特写，客厅与白板位置保持一致。",
                   "en": "Dad circles the 矢 portion on the whiteboard and nods. The daughter points at it with a bright smile; her little brother claps and giggles on the rug nearby. Use warm medium shots and a close-up of the daughter, keeping the room and whiteboard position consistent."},
        "lines_zh": [{"cast": "father", "text": "这个「医」在古代原本指装弓箭的袋子，后来被借用来表示医治的「医」。"}, {"cast": "daughter", "text": "所以「矢」原来是一支箭！我记住啦。"}, {"cast": "son", "text": "呀！咯咯。"}],
        "lines_en": [{"cast": "father", "text": "In ancient texts, 医 originally named a container for arrows. It was later borrowed to mean healing."}, {"cast": "daughter", "text": "So 矢 is an arrow! I can remember that."}, {"cast": "son", "text": "Yah! Hee-hee."}],
        "on_screen": {"zh": "矢 = 箭　｜　「医」原是古字，后被借用", "en": "矢 = arrow　｜　医 was an older character, later reused"}, "sfx": "soft_chime",
        "teaching_note": {"zh": "强调「借用」而不是「删掉笔画」：繁体「醫」与简体「医」不是简单的一一减笔关系。不要把某一年或某个人当作简化字的唯一发明者。", "en": "Emphasise 'reused': simplified 医 is not just 醫 with strokes removed. Do not credit a single inventor or year without a cited source."},
    },
    {
        "key": "retell", "duration": 15, "cast": ["father", "daughter", "son"],
        "title": {"zh": "换我当小老师", "en": "The little teacher retells it"},
        "purpose": {"zh": "让女儿用自己的话复述「醫」与「医」的字形线索，完成一次主动回忆；全家给予温暖回应。", "en": "Let the daughter retell the character clues in her own words and receive warm family feedback."},
        "visual": {"zh": "女儿站在小白板旁，开心地用小手指着「醫」和「医」，转头看向爸爸和镜头；爸爸坐在地毯上笑着鼓掌，弟弟也在一旁拍手大笑。保留同一间温暖客厅、午后阳光与三人的服装。最后可自然切到全家靠近的温馨画面。",
                   "en": "The daughter stands by the whiteboard and points happily at 醫 and 医 while she retells the story, glancing toward Dad and the camera. Dad sits on the rug clapping proudly; her little brother claps and laughs beside him. Keep the same warm living room, afternoon light and clothing."},
        "lines_zh": [{"cast": "daughter", "text": "我记住啦！繁体「醫」下面有酒坛「酉」，今天的「医」里有「匚」和「矢」，像一个小箭袋。每个汉字都有自己的故事！"}, {"cast": "father", "text": "讲得真好！"}, {"cast": "son", "text": "咯咯，呀！"}],
        "lines_en": [{"cast": "daughter", "text": "I remember! Old 醫 has the wine jar 酉 below, and today's 医 has 匚 and 矢, like a little arrow bag. Every character has a story!"}, {"cast": "father", "text": "Beautifully told!"}, {"cast": "son", "text": "Hee-hee, yay!"}],
        "on_screen": {"zh": "醫：酉 + 殹 → 医：匚 + 矢", "en": "醫: 酉 + 殹 → 医: 匚 + 矢"}, "sfx": "",
        "teaching_note": {"zh": "给女儿约 10–11 秒自然说完；父亲和儿子只给短回应。若实际配音超过镜头长度，在 Edit 中调整节奏或把这句拆成两个镜头，不要重新生成视频来迁就音频。", "en": "Give the daughter about 10–11 seconds to speak naturally; the father and son reply briefly. If real TTS is longer, tune timing in Edit or split this beat rather than regenerating video to fit audio."},
    },
    {
        "key": "closing", "duration": 9, "cast": ["father", "daughter", "son"],
        "title": {"zh": "温暖的收尾", "en": "A warm closing"},
        "purpose": {"zh": "用爸爸的一句话和全家人的笑容收束：汉字像一扇小窗户，藏着古人的生活。", "en": "Close with Dad's gentle thought and the family's smiles: characters are little windows into how people lived."},
        "visual": {"zh": "暖色夕阳铺满客厅，女儿轻轻靠在爸爸身边，爸爸温柔地看着她和弟弟，弟弟抱着玩具、抬头露出灿烂的笑容。镜头慢慢拉远成温暖的家庭全景，画面右侧留出干净的标题区域；光线柔和，人物表情自然、不夸张。",
                   "en": "Warm late-afternoon light fills the living room. The daughter leans gently against Dad, who looks lovingly at her and her little brother; the one-year-old hugs his toy and gives a bright, gummy smile. The camera slowly pulls back into a cosy family wide shot with clean negative space for the closing title."},
        "lines_zh": [{"cast": "father", "text": "每一个汉字，都像一扇小窗户，藏着古人的生活。下次我们再一起找找，好不好？"}, {"cast": "daughter", "text": "好！"}, {"cast": "son", "text": "咯咯，呀！"}],
        "lines_en": [{"cast": "father", "text": "Every character is a tiny window into how people lived. Shall we discover another one next time?"}, {"cast": "daughter", "text": "Yes!"}, {"cast": "son", "text": "Hee-hee, yay!"}],
        "on_screen": {"zh": "汉字里，藏着生活。", "en": "A character holds a world of stories."}, "sfx": "soft_chime",
        "teaching_note": {"zh": "结尾不追加未经核实的历史事实；让情绪自然收束，音乐淡出。", "en": "Add no new factual claims here; let the warmth land and fade the music gently."},
    },
]


ENGLISH_SPEC = {
    "subject": "english", "kind": "language_lesson", "icon": "En",
    "title": {"en": "English in Action · Situational English", "zh": "English in Action · 情境英语课"},
    "subtitle": {"en": "Learn useful English through a situation, natural dialogue and guided practice.",
                 "zh": "在真实情境中学习实用英语：高频词、自然对话和跟读练习。"},
    "description": {"en": "Warm communicative English micro-lesson with IPA, timed captions and two voices.",
                    "zh": "交际型英语微课：音标、逐词字幕、师生双声与替换练习。"},
    "tags": ["English", "dialogue", "IPA", "role-play"],
    "defaults": {"topic": "Ordering food politely", "grade": "小学高年级", "language": "en", "duration_sec": 100,
                 "objectives": "Use three polite expressions to order food and respond naturally.",
                 "style": "Bright, friendly café setting; clean graphics; natural teacher and student voices.",
                 "must_include": "Listen → notice → repeat → role-play. Pause briefly after each practice prompt.",
                 "source_notes": ""},
    "format_defaults": {"width": 1920, "height": 1080, "fps": 30},
    "default_cast": [
        {"id": "teacher", "name": {"en": "Ms. Lin", "zh": "林老师"}, "role": {"en": "Teacher", "zh": "老师"},
         "description": {"en": "A friendly English teacher in a bright café-style studio.", "zh": "亲切的英语老师，身处明亮的咖啡馆风格教室。"},
         "voice_id": "English_Graceful_Lady",
         "voice_style": {"en": "Clear, warm, natural pacing for young learners.", "zh": "清晰温暖，语速适合低龄学习者。"}},
        {"id": "student", "name": {"en": "Mia", "zh": "Mia"}, "role": {"en": "Student", "zh": "学生"},
         "description": {"en": "A curious pupil practising English at a café table.", "zh": "在咖啡桌旁练习英语的好奇小学生。"},
         "voice_id": "English_PlayfulGirl",
         "voice_style": {"en": "Light, playful and natural.", "zh": "轻快自然，略带童声。"}},
    ],
    "outline": [
        {"key": "hook", "duration": 10, "cast": ["teacher", "student"],
         "title": {"zh": "场景开场", "en": "A real situation"}, "purpose": {"zh": "听一段点餐对话，猜猜他们在做什么。", "en": "Hear a tiny café exchange and notice the purpose."},
         "visual": {"zh": "明亮咖啡馆柜台前，老师微笑扮演顾客，学生扮演店员，两人完成一次简短点餐。镜头自然推近，字幕逐词高亮。", "en": "At a bright café counter the teacher plays the customer and the student the server in a short exchange. Push in gently as captions highlight word by word."},
         "lines_zh": [{"cast": "teacher", "text": "Could I have a cup of hot chocolate, please?"}, {"cast": "student", "text": "Of course! Anything else?"}],
         "lines_en": [{"cast": "teacher", "text": "Could I have a cup of hot chocolate, please?"}, {"cast": "student", "text": "Of course! Anything else?"}],
         "on_screen": {"zh": "Could I have …, please?", "en": "Could I have …, please?"}, "sfx": "soft_chime"},
        {"key": "words", "duration": 20, "cast": ["teacher"],
         "title": {"zh": "三个关键词", "en": "Three useful chunks"}, "purpose": {"zh": "理解 polite / order / anything else 的意思和读音。", "en": "Notice meaning, pronunciation and IPA."},
         "visual": {"zh": "干净的图形卡片依次出现：polite /pəˈlaɪt/、order /ˈɔːdə(r)/、anything else /ˈeniθɪŋ els/；老师画外音清晰示范，每张卡后留半秒跟读。", "en": "Clean vocabulary cards appear with IPA: polite /pəˈlaɪt/, order /ˈɔːdə(r)/, anything else /ˈeniθɪŋ els/. The teacher models each; leave half a second to repeat."},
         "lines_zh": [{"cast": "teacher", "text": "polite. Order. Anything else. Your turn: polite."}],
         "lines_en": [{"cast": "teacher", "text": "polite. Order. Anything else. Your turn: polite."}],
         "on_screen": {"zh": "polite /pəˈlaɪt/ · order /ˈɔːdə(r)/ · anything else /ˈeniθɪŋ els/", "en": "polite /pəˈlaɪt/ · order /ˈɔːdə(r)/ · anything else /ˈeniθɪŋ els/"}, "sfx": ""},
        {"key": "model", "duration": 25, "cast": ["teacher", "student"],
         "title": {"zh": "对话里的用法", "en": "Language in action"}, "purpose": {"zh": "观察礼貌点餐的问答结构，注意语调。", "en": "Notice the polite question-and-answer pattern and intonation."},
         "visual": {"zh": "回到咖啡馆场景。学生第一次扮演顾客，老师扮演店员，完成点餐和回应；镜头在人物之间自然切换，字幕标出重点短语。", "en": "Back at the café, the student now plays the customer and the teacher the server. Use natural shot-reverse-shot coverage and highlight the target phrases."},
         "lines_zh": [{"cast": "student", "text": "Could I have a sandwich, please?"}, {"cast": "teacher", "text": "Sure. Anything else?"}, {"cast": "student", "text": "No, thank you. That's all."}],
         "lines_en": [{"cast": "student", "text": "Could I have a sandwich, please?"}, {"cast": "teacher", "text": "Sure. Anything else?"}, {"cast": "student", "text": "No, thank you. That's all."}],
         "on_screen": {"zh": "Could I have …? · Anything else? · That's all.", "en": "Could I have …? · Anything else? · That's all."}, "sfx": ""},
        {"key": "practice", "duration": 25, "cast": ["teacher", "student"],
         "title": {"zh": "换你来说", "en": "Your turn to order"}, "purpose": {"zh": "用替换词完成两次半开放口语练习。", "en": "Substitute new words and complete two short speaking turns."},
         "visual": {"zh": "老师指向菜单上的三个选项：a glass of water / a bowl of noodles / an apple；学生依次用目标句式替换。每次提问后出现两秒倒计时，留给屏幕前的学习者开口。咖啡馆背景保持连贯。", "en": "The teacher points to three menu choices: a glass of water, a bowl of noodles, an apple. The student substitutes each into the target pattern. After each prompt, show a two-second pause for the viewer to speak, keeping the café background continuous."},
         "lines_zh": [{"cast": "teacher", "text": "Try it: a glass of water. Could I have…?"}, {"cast": "teacher", "text": "Now: a bowl of noodles. Your turn!"}],
         "lines_en": [{"cast": "teacher", "text": "Try it: a glass of water. Could I have…?"}, {"cast": "teacher", "text": "Now: a bowl of noodles. Your turn!"}],
         "on_screen": {"zh": "a glass of water · a bowl of noodles · an apple", "en": "a glass of water · a bowl of noodles · an apple"}, "sfx": "soft_chime"},
        {"key": "recap", "duration": 20, "cast": ["teacher", "student"],
         "title": {"zh": "带走三句话", "en": "Take three lines with you"}, "purpose": {"zh": "回顾目标表达并布置一个生活小任务。", "en": "Recap the chunks and set a tiny real-life challenge."},
         "visual": {"zh": "老师与学生并排面向镜头，三张句式卡依次出现；最后学生挥手，老师指向一张写着 Your turn: order something politely at home. 的挑战卡。", "en": "Teacher and student face the camera side by side while three phrase cards appear. The student waves as the teacher points to a challenge card: 'Your turn: order something politely at home.'"},
         "lines_zh": [{"cast": "teacher", "text": "Could I have…? Anything else? That's all. Use one of them today!"}],
         "lines_en": [{"cast": "teacher", "text": "Could I have…? Anything else? That's all. Use one of them today!"}],
         "on_screen": {"zh": "Could I have …? · Anything else? · That's all.", "en": "Could I have …? · Anything else? · That's all."}, "sfx": "soft_chime"},
    ],
    "accuracy_checklist": ["Check grammar, IPA and punctuation.", "Keep prompts short enough for real-time repetition."],
    "music": {"direction": "Light café acoustic guitar and soft brushes, cheerful and unobtrusive.", "volume": 0.10},
    "prompt_guide": ["Clear, friendly educational studio-café, natural lighting, consistent character appearance.",
                     "Captions highlight words as spoken; keep target phrases on screen long enough to read."],
}


MATH_SPEC = {
    "subject": "math", "kind": "concept_lesson", "icon": "∑",
    "title": {"en": "Math, Clearly · Concept Studio", "zh": "Math, Clearly · 数学概念精讲"},
    "subtitle": {"en": "Intuition → definition → worked example → common mistake → practice.",
                 "zh": "直觉 → 定义 → 例题 → 易错点 → 练习，让数学看得见。"},
    "description": {"en": "Visual math micro-lesson (e.g. derivatives, limits) with verified algebra, step reveals and bilingual output.",
                    "zh": "可视化数学微课（如导数、极限）：符号计算核验、分步揭示、支持中英双语成片。"},
    "tags": ["math", "derivatives", "limits", "worked example"],
    "defaults": {"topic": "导数：看见瞬间的变化", "grade": "高中", "language": "zh-CN", "duration_sec": 110,
                 "objectives": "能从平均变化率过渡到瞬时变化率，解释导数的定义并完成一个多项式求导例题。",
                 "style": "Clean light studio, hand-drawn diagrams beside crisp vector math; calm, confident teacher voice.",
                 "must_include": "An interactive pause before the worked example; highlight the common sign/limit mistake.",
                 "source_notes": ""},
    "format_defaults": {"width": 1920, "height": 1080, "fps": 30},
    "default_cast": [
        {"id": "teacher", "name": {"en": "The Math Mentor", "zh": "数学老师"}, "role": {"en": "Explainer", "zh": "讲解者"},
         "description": {"en": "A calm teacher in a bright studio with a glass board and a small animated graph.", "zh": "从容的数学老师，身处明亮工作室，身旁有可动画演示的函数图。"},
         "voice_id": "Chinese (Mandarin)_Gentle_Youth",
         "voice_style": {"en": "Measured, clear, never hurried; pauses before key steps.", "zh": "清晰从容，关键步骤前留半拍，不赶进度。"}},
    ],
    "outline": [
        {"key": "hook", "duration": 10, "cast": ["teacher"],
         "title": {"zh": "一个真实问题", "en": "A real question"}, "purpose": {"zh": "从车速表或曲线切线引入瞬时变化。", "en": "Introduce instantaneous change through a speedometer or tangent line."},
         "visual": {"zh": "晨光中的工作室，老师站在透明书写板旁。一条平滑曲线缓缓画出，一个动点沿曲线移动，速度读数随之变化。镜头慢慢推近到动点处的切线。", "en": "A bright studio; a smooth curve draws itself as a moving point travels along it. A speed readout changes and the camera eases toward the tangent at the point."},
         "lines_zh": [{"cast": "teacher", "text": "汽车的速度表能告诉我们某一瞬间有多快。可在数学里，我们怎样描述一条曲线在「这一刻」到底有多陡呢？"}],
         "lines_en": [{"cast": "teacher", "text": "A speedometer tells us how fast a car is moving in one instant. But how can mathematics describe how steep a curve is at exactly one moment?"}],
         "on_screen": {"zh": "某一瞬间，有多快？", "en": "How fast — at one instant?"}, "sfx": ""},
        {"key": "intuition", "duration": 20, "cast": ["teacher"],
         "title": {"zh": "从割线到切线", "en": "From secant to tangent"}, "purpose": {"zh": "用两点的平均变化率逐步逼近一点的瞬时变化率。", "en": "Move from an average rate over an interval to an instantaneous rate at a point."},
         "visual": {"zh": "图形动画：曲线 y=f(x) 上取点 P 和附近点 Q，画出割线并显示斜率公式 (f(x+h)−f(x))/h。Q 逐步靠近 P，h 的数值从 1 变成 0.1、0.01，割线肉眼可见地接近切线。数字与公式均为清晰的矢量图形。", "en": "Graph animation: points P and Q on y=f(x), a secant line, and the slope (f(x+h)−f(x))/h. Q slides toward P as h goes 1 → 0.1 → 0.01; the secant visibly approaches the tangent. All formulas are crisp vector graphics."},
         "lines_zh": [{"cast": "teacher", "text": "先看两点之间的平均变化率：纵坐标的差除以横坐标的差。让第二点 Q 沿着曲线不断靠近 P，h 越来越小，割线的斜率就越来越接近切线的斜率。"}],
         "lines_en": [{"cast": "teacher", "text": "Start with the average rate between two points: the change in y divided by the change in x. Now let Q slide toward P, so h shrinks. The secant slope gets closer and closer to the tangent slope."}],
         "on_screen": {"zh": "割线斜率 = [f(x+h) − f(x)] / h　→　切线斜率", "en": "secant slope = [f(x+h) − f(x)] / h　→　tangent slope"}, "sfx": ""},
        {"key": "definition", "duration": 20, "cast": ["teacher"],
         "title": {"zh": "导数的定义", "en": "The derivative, defined"}, "purpose": {"zh": "把逼近过程写成极限定义，并说明 f′(x) 的读法与意义。", "en": "Turn the limiting process into the formal definition and interpret f′(x)."},
         "visual": {"zh": "刚才的割线动画定格，公式在画面中央逐项显现：f′(x)=lim(h→0)[f(x+h)−f(x)]/h。每个符号出现时，用细线回指到图中的对应部分：h 对应水平增量，分子对应竖直增量。最后出现「f′(x) = 曲线在 x 处的切线斜率」。", "en": "Freeze the secant animation. The formula f′(x)=lim(h→0)[f(x+h)−f(x)]/h assembles in the centre, each symbol linked by a thin line to its visual meaning: h the horizontal step, the numerator the vertical change. Finish with 'f′(x) = slope of the tangent at x'."},
         "lines_zh": [{"cast": "teacher", "text": "把这个逼近过程写成极限，就是导数：f′(x) 等于 h 趋近于零时，[f(x+h)−f(x)] 除以 h 的极限。它读作 f prime of x，表示曲线在 x 处的切线斜率。"}],
         "lines_en": [{"cast": "teacher", "text": "Writing that limiting process as a limit gives the derivative: f′(x) is the limit as h approaches zero of [f(x+h)−f(x)] divided by h. It is the slope of the tangent at x."}],
         "on_screen": {"zh": "f′(x) = limₕ→₀ [f(x+h) − f(x)] / h", "en": "f′(x) = limₕ→₀ [f(x+h) − f(x)] / h"}, "sfx": ""},
        {"key": "example", "duration": 30, "cast": ["teacher"],
         "title": {"zh": "例题：一步一步算", "en": "Worked example, step by step"}, "purpose": {"zh": "求 f(x)=x² 的导数并求 x=3 处切线斜率；每一步先留思考时间。", "en": "Differentiate f(x)=x², find the tangent slope at x=3, and pause before each revealed step."},
         "visual": {"zh": "左侧是 f(x)=x² 的图象和点 (3,9) 处的切线；右侧是清晰的三步推导板。第1步展开 (x+h)²；第2步化简差商得到 2x+h；第3步令 h→0 得 2x。每一步先出现「想一想」一秒，再揭示；最后在图象上标出 x=3 时斜率为 6。", "en": "Left: graph of f(x)=x² with the tangent at (3,9). Right: a clear three-step board. Step 1 expands (x+h)²; step 2 simplifies the difference quotient to 2x+h; step 3 lets h→0 to get 2x. Pause for thought before each reveal; finally mark slope 6 at x=3 on the graph."},
         "lines_zh": [{"cast": "teacher", "text": "来看 f(x) 等于 x 的平方。第一步，展开 (x+h)² 得 x²+2xh+h²。第二步，减去 x²，再除以 h，得到 2x+h。第三步，让 h 趋近于零，得到 f′(x)=2x。所以当 x=3 时，斜率是 6。"}],
         "lines_en": [{"cast": "teacher", "text": "Take f(x)=x². First expand (x+h)² to get x²+2xh+h². Next subtract x² and divide by h: that leaves 2x+h. Let h approach zero and f′(x)=2x. At x=3 the tangent slope is 6."}],
         "on_screen": {"zh": "f(x)=x²　→　f′(x)=2x　→　f′(3)=6", "en": "f(x)=x²　→　f′(x)=2x　→　f′(3)=6"}, "sfx": "soft_chime"},
        {"key": "pitfall", "duration": 15, "cast": ["teacher"],
         "title": {"zh": "最容易漏掉的一步", "en": "The step people miss"}, "purpose": {"zh": "指出必须先约去 h 再取极限，h=0 不能直接代入。", "en": "Highlight why h cannot simply be set to zero before cancelling."},
         "visual": {"zh": "分屏对照：左边错误写法把 h=0 直接代入差商得到 0/0，被红色斜线划过；右边是正确路径：先展开、约分，再令 h→0。镜头轻推到被圈出的「h≠0」。", "en": "Split-screen: the wrong move substitutes h=0 directly into the difference quotient and gets 0/0, crossed out in red. The correct path expands, cancels, then lets h→0. Push in on the circled h≠0."},
         "lines_zh": [{"cast": "teacher", "text": "注意，求差商时 h 不能为零，否则会出现 0 除以 0。我们先展开、约分，最后才让 h 趋近于零。"}],
         "lines_en": [{"cast": "teacher", "text": "Careful: in the difference quotient h is not zero, or we get 0 over 0. Expand and cancel first; only then let h approach zero."}],
         "on_screen": {"zh": "先约分，再取极限（h ≠ 0）", "en": "Cancel first, then take the limit (h ≠ 0)"}, "sfx": "soft_chime"},
        {"key": "recap", "duration": 15, "cast": ["teacher"],
         "title": {"zh": "三句话带走", "en": "Three ideas to keep"}, "purpose": {"zh": "总结几何意义、定义和例题结果，并布置一分钟小练习。", "en": "Recap the geometric meaning, definition and example; offer a one-minute practice."},
         "visual": {"zh": "老师站回曲线图旁，画面上依次出现三张总结卡：① 导数是切线斜率；② 定义是差商的极限；③ (x²)′=2x。最后出现练习：用定义求 f(x)=x³ 的导数的第一步展开式。", "en": "The teacher returns to the curve. Three recap cards appear: derivative = tangent slope; definition = limit of the difference quotient; (x²)′=2x. End with a practice prompt: what is the first expansion for differentiating x³ from the definition?"},
         "lines_zh": [{"cast": "teacher", "text": "记住三件事：导数是切线的斜率；定义是差商的极限；还有，先约分再取极限。试试看：用定义写出 x³ 的第一步展开式。"}],
         "lines_en": [{"cast": "teacher", "text": "Remember three things: the derivative is the tangent slope; its definition is the limit of the difference quotient; cancel before taking the limit. Try it: write the first expansion for the derivative of x³ from the definition."}],
         "on_screen": {"zh": "① 切线斜率　② 差商的极限　③ 先约分，再取极限", "en": "① tangent slope　② limit of the difference quotient　③ cancel, then take the limit"}, "sfx": "soft_chime"},
    ],
    "accuracy_checklist": [
        "Verify every algebraic step symbolically (e.g. SymPy) before recording; never trust prose alone.",
        "Check that h≠0 is clear before cancelling and that the limit is taken afterwards.",
        "Formula glyphs must be deterministic vector typesetting; do not let a video/image model draw them.",
    ],
    "music": {"direction": "Soft minimal piano and warm pads, thoughtful and light.", "volume": 0.08},
    "prompt_guide": ["Clean studio with graph board; calm teacher; visuals must never carry handwritten formulas — overlay vector math.",
                     "Pause between each step in the narration; animate only one idea at a time."],
}


SCIENCE_SPEC = {
    "subject": "science", "kind": "inquiry_lesson", "icon": "⚗",
    "title": {"en": "Science Lab · Inquiry Studio", "zh": "Science Lab · 科学探究课"},
    "subtitle": {"en": "Phenomenon → prediction → investigation → explanation → real world.",
                 "zh": "现象 → 预测 → 探究 → 解释 → 迁移，用证据说话。"},
    "description": {"en": "Inquiry science micro-lesson with labelled diagrams, safe investigation and misconception check.",
                    "zh": "探究式科学微课：标注清晰的图示、安全实验、概念辨析与生活迁移。"},
    "tags": ["science", "inquiry", "experiment", "labelled diagram"],
    "defaults": {"topic": "树叶为什么会变色？", "grade": "初中", "language": "zh-CN", "duration_sec": 110,
                 "objectives": "用叶绿素分解和花青素显色解释秋季叶片变色，并能区分「叶绿素完全消失」这一常见误解。",
                 "style": "Bright natural-science studio and outdoor autumn light; clean diagram overlays; calm curious voice.",
                 "must_include": "A prediction pause before the leaf-pigment demonstration; one labelled leaf diagram; safety note.",
                 "source_notes": ""},
    "format_defaults": {"width": 1920, "height": 1080, "fps": 30},
    "default_cast": [
        {"id": "teacher", "name": {"en": "The Science Guide", "zh": "科学老师"}, "role": {"en": "Guide", "zh": "引导者"},
         "description": {"en": "An approachable science teacher with a natural-history studio table and a leaf specimen.", "zh": "亲切的科学老师，站在自然观察桌旁，手边有秋叶标本。"},
         "voice_id": "Chinese (Mandarin)_Warm_Bestie",
         "voice_style": {"en": "Curious and warm, inviting prediction rather than announcing facts.", "zh": "温暖有好奇心，先邀请预测再揭示解释。"}},
    ],
    "outline": [
        {"key": "wonder", "duration": 12, "cast": ["teacher"],
         "title": {"zh": "一个秋天的问题", "en": "An autumn question"}, "purpose": {"zh": "从真实落叶现象引发好奇。", "en": "Spark curiosity with a familiar autumn phenomenon."},
         "visual": {"zh": "工作室窗外是金黄色的秋树，桌上一片绿色叶片和一片黄色叶片并排。老师拿起两片叶子，镜头缓缓推近叶脉。", "en": "Golden autumn trees outside the window; one green leaf and one yellow leaf lie side by side. The teacher lifts them as the camera pushes in on the veins."},
         "lines_zh": [{"cast": "teacher", "text": "夏天还是绿油油的叶子，为什么一到秋天，就会变成黄色、橙色甚至红色呢？"}],
         "lines_en": [{"cast": "teacher", "text": "Why do leaves that are green all summer turn yellow, orange — even red — in autumn?"}],
         "on_screen": {"zh": "绿色 → 金黄？", "en": "Green → gold?"}, "sfx": ""},
        {"key": "predict", "duration": 15, "cast": ["teacher"],
         "title": {"zh": "先猜一猜", "en": "Predict first"}, "purpose": {"zh": "让学习者先预测，再观察。", "en": "Ask for a prediction before any explanation."},
         "visual": {"zh": "画面上出现两个选项卡片：A. 叶片里长出了全新的黄色颜料；B. 原来就在叶片里的色素显露出来了。老师微笑指向两张卡，屏幕下方出现两秒倒计时。", "en": "Two choice cards appear: A. the leaf makes a brand-new yellow pigment; B. pigments already in the leaf become visible. The teacher gestures between them; a two-second pause appears below."},
         "lines_zh": [{"cast": "teacher", "text": "先别急着看答案。你猜，是叶子长出了全新的黄色颜料，还是原本就有的色素显露出来了？停两秒，在心里选一个。"}],
         "lines_en": [{"cast": "teacher", "text": "Don't rush to the answer. Does the leaf make a brand-new yellow pigment, or do pigments already inside become visible? Pause for two seconds and choose."}],
         "on_screen": {"zh": "A 新颜料？　B 原本就有？", "en": "A new pigment?　B already there?"}, "sfx": "soft_chime"},
        {"key": "investigate", "duration": 25, "cast": ["teacher"],
         "title": {"zh": "纸层析小实验", "en": "A paper-chromatography investigation"}, "purpose": {"zh": "用安全的叶片色素分离演示提供证据。", "en": "Provide evidence with a safe leaf-pigment separation demonstration."},
         "visual": {"zh": "实验台近景：老师展示研磨后的绿叶色素提取液、滤纸条和展开液，戴好手套，把滤纸条下端浸入提取液（不浸没点样线）。镜头用延时动画展示色素沿滤纸向上分开：胡萝卜素、叶黄素、叶绿素a、叶绿素b。所有标注用矢量字幕叠加，安全提示清晰可见。", "en": "Tabletop close-up: the teacher shows a green leaf-pigment extract, a chromatography strip and solvent, wears gloves, and dips the strip without submerging the sample line. A time-lapse animation separates the pigments up the paper: carotene, xanthophyll, chlorophyll a and b. All labels are vector overlays; safety notes are clear."},
         "lines_zh": [{"cast": "teacher", "text": "我们做个纸层析实验。叶片里的色素会跟着展开液沿滤纸向上移动，不同色素跑得快慢不同。注意，展开液由老师操作，闻到气味要通风，不要自己接触。看，黄色和绿色真的分开了！"}],
         "lines_en": [{"cast": "teacher", "text": "Let's run a paper-chromatography demonstration. Leaf pigments travel up the strip with the solvent, at different speeds. This solvent is handled by an adult in a ventilated area — do not try it unsupervised. Look: the yellow and green bands really do separate!"}],
         "on_screen": {"zh": "叶绿素a · 叶绿素b · 叶黄素 · 胡萝卜素　（成人演示，注意通风）", "en": "chlorophyll a · chlorophyll b · xanthophyll · carotene　(adult demo, ventilated)"}, "sfx": "soft_chime"},
        {"key": "explain", "duration": 25, "cast": ["teacher"],
         "title": {"zh": "看见的原理", "en": "Making sense of it"}, "purpose": {"zh": "用色素含量和叶绿素分解解释颜色变化。", "en": "Explain colour change using pigment levels and chlorophyll breakdown."},
         "visual": {"zh": "清晰的矢量图示：一片叶子的剖面显示叶绿体中的叶绿素、叶黄素和胡萝卜素。用柱状条表示秋天日照变短、气温下降后，叶绿素合成减少并逐渐分解，原本被绿色遮盖的黄色、橙色类胡萝卜素显现出来；花青素在部分叶片中增加，带来红色。图解不要用AI生成的文字。", "en": "Clear vector diagram: a leaf cross-section shows chlorophyll, xanthophyll and carotene inside chloroplasts. Bars show that with shorter days and cooler nights, chlorophyll is made less and breaks down, so yellow/orange carotenoids that were masked become visible; anthocyanins rise in some leaves, producing reds. No AI-rendered labels."},
         "lines_zh": [{"cast": "teacher", "text": "答案是 B。叶片里原本就有叶黄素和胡萝卜素，只是夏天叶绿素很多，把它们的颜色遮住了。秋天日照变短，叶绿素逐渐分解，黄色和橙色才显露出来。有些叶子还会合成花青素，于是变成红色。"}],
         "lines_en": [{"cast": "teacher", "text": "The answer is B. Leaves already contain xanthophyll and carotene, but lots of chlorophyll masks them in summer. As days shorten, chlorophyll breaks down and the yellows and oranges show. Some leaves also make anthocyanins, which can look red."}],
         "on_screen": {"zh": "叶绿素减少 → 类胡萝卜素显现 → 部分叶片花青素增加", "en": "less chlorophyll → carotenoids show → anthocyanins in some leaves"}, "sfx": ""},
        {"key": "pitfall", "duration": 15, "cast": ["teacher"],
         "title": {"zh": "真的是「叶子死了」吗？", "en": "Is the leaf dead?"}, "purpose": {"zh": "纠正「变色就是死亡」等常见误解，强调离层与养分回收。", "en": "Address the misconception that colour change simply means the leaf is dying."},
         "visual": {"zh": "常见误解卡出现：变色就代表叶子已经死了。老师轻轻摇头，随后用叶柄离层和养分回收的简洁动画说明：变色是受调控的过程，树木在落叶前会回收部分养分。最后给出「不是突然死亡，而是有准备的告别」。", "en": "Misconception card: 'colour change means the leaf is already dead.' The teacher shakes her head gently, then a simple animation shows the abscission layer and nutrient resorption: colour change is regulated, and trees recover nutrients before leaves drop."},
         "lines_zh": [{"cast": "teacher", "text": "变黄不等于叶子突然死了。叶片变色和脱落，是树木对季节变化的有序响应；在落叶之前，植物还会回收叶片里的一部分养分。"}],
         "lines_en": [{"cast": "teacher", "text": "Turning yellow does not mean the leaf has suddenly died. Colour change and leaf fall are regulated responses to the seasons; before a leaf drops, the tree recovers some of its nutrients."}],
         "on_screen": {"zh": "变色 ≠ 突然死亡　｜　离层与养分回收", "en": "colour change ≠ sudden death　｜　abscission and nutrient recovery"}, "sfx": "soft_chime"},
        {"key": "recap", "duration": 18, "cast": ["teacher"],
         "title": {"zh": "把发现带回家", "en": "Take the discoveryhome"}, "purpose": {"zh": "总结证据链并给出安全的户外观察任务。", "en": "Recap the evidence chain and suggest a safe outdoor observation."},
         "visual": {"zh": "三张总结卡：① 叶绿素减少；② 隐藏的类胡萝卜素显现；③ 有些叶片增加花青素。最后老师举起一片落叶，给出观察任务：明天捡两片不同颜色的落叶，看看叶脉和边缘有什么不同。", "en": "Three recap cards: 1. chlorophyll decreases; 2. hidden carotenoids show; 3. some leaves add anthocyanins. The teacher holds up a fallen leaf and offers a task: collect two differently coloured fallen leaves tomorrow and compare their veins and margins."},
         "lines_zh": [{"cast": "teacher", "text": "记住：秋天不是给叶子上色，而是让原本藏着的颜色现身。明天捡两片不同颜色的落叶，看看叶脉和边缘有什么不同吧。"}],
         "lines_en": [{"cast": "teacher", "text": "Remember: autumn does not simply paint leaves — it lets colours that were hidden come forward. Tomorrow, find two fallen leaves of different colours and compare their veins and margins."}],
         "on_screen": {"zh": "① 叶绿素减少　② 类胡萝卜素显现　③ 花青素增加", "en": "① less chlorophyll　② carotenoids show　③ anthocyanins rise"}, "sfx": "soft_chime"},
    ],
    "accuracy_checklist": [
        "Use 'yellow/orange carotenoids', not 'new yellow pigment made in autumn'.",
        "Do not claim all leaves turn red; anthocyanins are species- and condition-dependent.",
        "Include adult supervision / ventilation safety text for any solvent demonstration.",
    ],
    "music": {"direction": "Gentle marimba, airy pads and a soft pulse; curious and calm.", "volume": 0.08},
    "prompt_guide": ["Natural-science studio with warm wood, green plants and autumn light; clean diagram overlays.",
                     "Do not let the video model produce labels or formulas; use vector graphics. Keep experiments safe and never encourage unsupervised solvent use."],
}


# ---------------------------------------------------------------------------
# Manim-ready starter beats
# ---------------------------------------------------------------------------
# The math blueprint is deliberately vector-native: DeepSeek can still edit it,
# but even the zero-planning starter can be rendered locally for free.  Other
# blueprints keep photorealistic/live beats as generated footage; the planner
# switches individual etymology/diagram beats to Manim when the topic calls for it.
MATH_MANIM_BEATS = {
    "hook": {
        "title": "导数：看见瞬间的变化", "theme": "midnight", "beats": [
            {"kind": "plot", "heading": "某一瞬间，汽车有多快？", "function": "0.35*x**2+0.5*x+1",
             "x_min": 0, "x_max": 5, "y_min": 0, "y_max": 11, "tangent_at": 3,
             "formula": "f(x)=0.35x^2+0.5x+1",
             "caption": "把曲线想象成一辆车的位置—时间图：某一瞬间的速度有多快？",
             "note": "先观察图像：曲线上某一点的切线有多陡？", "weight": 1.0},
        ],
    },
    "intuition": {
        "title": "从割线到切线", "theme": "midnight", "beats": [
            {"kind": "plot", "heading": "让第二点越来越靠近", "function": "x**2",
             "x_min": -1, "x_max": 3.2, "y_min": -1, "y_max": 10, "tangent_at": 2,
             "formula": "f(x)=x^2", "caption": "当 h→0，割线的斜率越来越接近切线的斜率。",
             "note": "先看几何直观：平均变化率怎样变成瞬时变化率？", "weight": 1.0},
            {"kind": "formula", "heading": "平均变化率 → 瞬时变化率", "label": "secant → tangent",
             "tex": r"\frac{f(x+h)-f(x)}{h}\;\longrightarrow\;f'(x)\quad(h\to 0)",
             "note": "分子是纵向改变量，分母是横向改变量。", "weight": 1.15},
        ],
    },
    "definition": {
        "title": "导数的定义", "theme": "midnight", "beats": [
            {"kind": "formula", "heading": "导数的定义", "label": "DEFINITION",
             "tex": r"f'(x)=\lim_{h\to 0}\frac{f(x+h)-f(x)}{h}",
             "note": "它表示曲线在 x 处的切线斜率。", "weight": 1.2},
            {"kind": "bullets", "heading": "它在说什么？", "items": [
                {"text": "分子：函数的改变量", "note": "f(x+h) − f(x)"},
                {"text": "分母：自变量的改变量", "note": "h"},
                {"text": "让 h→0：从平均走向瞬时", "note": "先约分，再取极限"},
            ], "note": "f′(x) 读作 f prime of x。", "weight": 1.0},
        ],
    },
    "example": {
        "title": "例题：x² 的导数", "theme": "midnight", "beats": [
            {"kind": "plot", "heading": "例题：f(x)=x²，求 x=3 处的切线斜率", "function": "x**2",
             "x_min": -1, "x_max": 4, "y_min": -1, "y_max": 17, "tangent_at": 3,
             "formula": "f(x)=x^2", "caption": "先观察图像：在 x=3 处，切线斜率是 6。",
             "note": "接下来，用导数的定义把 6 算出来。", "weight": 1.0},
            {"kind": "steps", "heading": "用定义一步一步算", "steps": [
                {"tex": "(x+h)^2=x^2+2xh+h^2", "text": "第一步：展开平方"},
                {"tex": r"\frac{(x+h)^2-x^2}{h}=2x+h", "text": "第二步：减去 x²，再除以 h（h≠0）"},
                {"tex": r"\lim_{h\to 0}(2x+h)=2x", "text": "第三步：令 h 趋近于 0", "emphasis": True},
            ], "note": "先约分，再取极限：f′(x)=2x。", "weight": 1.7},
            {"kind": "bullets", "heading": "答案与几何意义", "items": [
                {"text": "f′(x)=2x", "note": "对任意 x 的导函数"},
                {"text": "f′(3)=6", "note": "代入 x=3"},
                {"text": "几何意义：x=3 处的切线斜率", "note": "图像在这一点有多陡"},
            ], "note": "每一步都先约去 h，再令 h→0。", "weight": 1.0},
        ],
    },
    "pitfall": {
        "title": "先约分，再取极限", "theme": "midnight", "beats": [
            {"kind": "compare", "heading": "最容易漏掉的一步",
             "left": {"title": "先代入 h = 0", "tex": r"\frac{0}{0}", "text": "差商没有意义，不能直接得到答案。", "tone": "bad"},
             "right": {"title": "先展开、约分", "tex": "f'(x)=2x", "text": "再令 h → 0，得到切线斜率。", "tone": "good"},
             "note": "核心区别：h ≠ 0 时才能约去 h。", "weight": 1.0},
        ],
    },
    "recap": {
        "title": "三句话带走", "theme": "midnight", "beats": [
            {"kind": "bullets", "heading": "三句话带走", "items": [
                {"text": "导数是切线的斜率", "note": "几何意义"},
                {"text": "定义是差商的极限", "note": "f′(x)=limₕ→₀ [f(x+h)−f(x)]/h"},
                {"text": "先约分，再取极限", "note": "h≠0 时才能约去 h"},
            ], "note": "导数是切线斜率；定义是差商的极限；先约分再取极限。", "weight": 1.15},
            {"kind": "formula", "heading": "一分钟小练习", "label": "TRY IT",
             "tex": r"(x+h)^3-x^3=\;?",
             "note": "第一步：展开完全立方，再减去 x³，最后除以 h。", "weight": 0.85},
        ],
    },
}


def _attach_manim_blueprints(spec: dict, mapping: dict) -> None:
    for block in spec.get("outline") or []:
        scoreboard = mapping.get(block.get("key"))
        if isinstance(scoreboard, dict):
            block["visual_mode"] = "manim"
            block["manim"] = copy.deepcopy(scoreboard)


_attach_manim_blueprints(MATH_SPEC, MATH_MANIM_BEATS)
MATH_SPEC["tags"] = list(dict.fromkeys(list(MATH_SPEC.get("tags") or []) + ["Manim", "vector animation"]))
MATH_SPEC["prompt_guide"] = list(MATH_SPEC.get("prompt_guide") or []) + [
    "The starter is Manim-ready: keep formula, graph and deduction beats as local vector animation instead of paid MiniMax footage.",
]


TEMPLATE_DEFS = [
    {
        "id": "builtin-edu-chinese", "category": "education", "subject": "chinese",
        "title": CHINESE_SPEC["title"], "subtitle": CHINESE_SPEC["subtitle"],
        "description": CHINESE_SPEC["description"], "tags": CHINESE_SPEC["tags"],
        "icon": CHINESE_SPEC["icon"], "spec": CHINESE_SPEC,
    },
    {
        "id": "builtin-edu-english", "category": "education", "subject": "english",
        "title": ENGLISH_SPEC["title"], "subtitle": ENGLISH_SPEC["subtitle"],
        "description": ENGLISH_SPEC["description"], "tags": ENGLISH_SPEC["tags"],
        "icon": ENGLISH_SPEC["icon"], "spec": ENGLISH_SPEC,
    },
    {
        "id": "builtin-edu-math", "category": "education", "subject": "math",
        "title": MATH_SPEC["title"], "subtitle": MATH_SPEC["subtitle"],
        "description": MATH_SPEC["description"], "tags": MATH_SPEC["tags"],
        "icon": MATH_SPEC["icon"], "spec": MATH_SPEC,
    },
    {
        "id": "builtin-edu-science", "category": "education", "subject": "science",
        "title": SCIENCE_SPEC["title"], "subtitle": SCIENCE_SPEC["subtitle"],
        "description": SCIENCE_SPEC["description"], "tags": SCIENCE_SPEC["tags"],
        "icon": SCIENCE_SPEC["icon"], "spec": SCIENCE_SPEC,
    },
]


def _general_outline(block, idx, cast_id, duration, title, purpose, visual, line, on_screen="", sfx=""):
    return {
        "key": "beat_%d" % idx, "duration": duration, "cast": [cast_id],
        "title": {"zh": title, "en": title}, "purpose": {"zh": purpose, "en": purpose},
        "visual": {"zh": visual, "en": visual},
        "lines_en": [{"cast": cast_id, "text": line}],
        "on_screen": {"zh": on_screen, "en": on_screen}, "sfx": sfx,
    }


def _general_spec(*, subject, kind, icon, title, subtitle, description, tags, defaults, cast,
                  beats, music, format_override=None, accuracy=None, prompt_guide=None):
    outline = []
    for i, (duration, cast_id, t, purpose, visual, line, on_screen, sfx) in enumerate(beats, 1):
        outline.append(_general_outline(None, i, cast_id, duration, t, purpose, visual, line, on_screen, sfx))
    spec = {
        "subject": subject, "kind": kind, "icon": icon, "title": title, "subtitle": subtitle,
        "description": description, "tags": tags, "defaults": defaults,
        "format_defaults": format_override or {"width": 1920, "height": 1080, "fps": 30},
        "default_cast": cast, "outline": outline, "music": music,
        "accuracy_checklist": accuracy or [
            "Verify every factual claim, statistic and product statement with the user's source.",
            "Clear rights for every supplied logo, clip, music track and real-person likeness before publishing.",
        ],
        "prompt_guide": prompt_guide or [
            "Keep composition clean with intentional camera movement; maintain subject and lighting continuity.",
            "Do not bake captions or logos into generated footage; add them as deterministic overlays.",
        ],
    }
    return spec


_HOST_CAST = {"id": "host", "name": {"en": "Mara", "zh": "Mara"}, "role": {"en": "Host / narrator", "zh": "主持人 / 旁白"},
              "description": {"en": "A warm, curious host in a bright studio; same outfit and hairstyle across shots.", "zh": "亲切、有好奇心的主持人，明亮演播室，镜头之间保持同一发型与服装。"},
              "voice_id": "English_Graceful_Lady", "voice_style": {"en": "Conversational, clear, lightly animated.", "zh": "自然交流、清晰，略有起伏。"}}
_PRESENTER_CAST = {"id": "presenter", "name": {"en": "Alex", "zh": "Alex"}, "role": {"en": "Presenter", "zh": "出镜讲解人"},
                   "description": {"en": "A friendly product guide in smart-casual clothes; consistent across studio and desk scenes.", "zh": "穿简洁休闲装的产品讲解人，在演播室与桌面场景中保持一致。"},
                   "voice_id": "English_Trustworth_Man", "voice_style": {"en": "Confident, helpful, brisk but not pushy.", "zh": "自信、有帮助，节奏明快但不推销腔。"}}
_ENERGETIC_CAST = {"id": "lead", "name": {"en": "Jules", "zh": "Jules"}, "role": {"en": "Lead voice / presenter", "zh": "主打旁白 / 出镜人"},
                   "description": {"en": "An upbeat, stylish presenter with a bright smile and one consistent casual outfit.", "zh": "明快有活力的出镜人，笑容明亮，保持同一套休闲造型。"},
                   "voice_id": "English_Upbeat_Woman", "voice_style": {"en": "Bright, energetic, natural; never shouty.", "zh": "明亮有活力、自然，不喊叫。"}}
_INTERVIEWER_CAST = {"id": "interviewer", "name": {"en": "The Interviewer", "zh": "采访者"}, "role": {"en": "Off-camera interviewer", "zh": "画外采访者"},
                     "description": {"en": "Unseen interviewer; calm curious voice only.", "zh": "不出镜，仅以冷静好奇的声音提问。"},
                     "voice_id": "English_ReservedYoungMan", "voice_style": {"en": "Calm, unobtrusive, never leading the witness.", "zh": "平静克制，不引导答案。"}}
_CITIZEN_CAST = {"id": "citizen", "name": {"en": "Mr. Chen", "zh": "陈先生"}, "role": {"en": "Interview subject", "zh": "受访者"},
                 "description": {"en": "A thoughtful older resident in a simple jacket, speaking in his own home or on the street.", "zh": "穿朴素外套、善于思考的年长居民，在家或街头受访。"},
                 "voice_id": "English_Trustworth_Man", "voice_style": {"en": "Measured, warm, natural pauses and breath.", "zh": "沉稳温暖，有自然停顿和呼吸感。"}}


GENERAL_TYPE_DEFS = [
    {
        "id": "builtin-general-explainer", "category": "explainer", "subject": "general", "icon": "✦",
        "title": {"en": "Explainer · 60s Concept Breakdown", "zh": "Explainer · 60 秒概念解释"},
        "subtitle": {"en": "Question → context → mechanism → recap, with clean motion graphics.", "zh": "提问 → 背景 → 原理 → 回顾，用干净的动态图形讲清楚。"},
        "description": {"en": "The versatile educational-style explainer for any concept, science question or how-it-works topic.", "zh": "通用的概念解释模板，适合科学问题、原理说明、知识科普。"},
        "tags": ["explainer", "how it works", "motion graphics", "60s"],
        "spec": _general_spec(
            subject="general", kind="explainer", icon="✦",
            title={"en": "Explainer · 60s Concept Breakdown", "zh": "Explainer · 60 秒概念解释"},
            subtitle={"en": "Question → context → mechanism → recap, with clean motion graphics.", "zh": "提问 → 背景 → 原理 → 回顾，用干净的动态图形讲清楚。"},
            description={"en": "The versatile educational-style explainer for any concept, science question or how-it-works topic.", "zh": "通用的概念解释模板，适合科学问题、原理说明、知识科普。"},
            tags=["explainer", "how it works", "motion graphics", "60s"],
            defaults={"topic": "Why does the sky turn red at sunset?", "grade": "General audience", "language": "en", "duration_sec": 60,
                      "objectives": "Explain in one sentence why scattering makes the low sun look redder.", "style": "Warm, bright studio and clean animated diagrams; calm natural sunlight.",
                      "must_include": "One everyday analogy, one clear diagram, a three-point recap.", "source_notes": ""},
            cast=[_HOST_CAST],
            beats=[
                (8, "host", "The red sunset question", "Ask the question everyone has seen but few can explain.",
                 "Mara stands by a large window at golden hour, holding a glass of water. A ray of sunlight crosses the frame. Slow push-in.",
                 "Why does the sky glow red and orange at sunset, when it was blue all afternoon?", "Why red at sunset?", ""),
                (12, "host", "Meet the atmosphere", "Introduce air molecules as tiny scatterers of incoming light.",
                 "A clean animated diagram: the Sun on the left, Earth on the right, a thin blue atmosphere ring. Light rays enter and small gas molecules scatter blue light in all directions.",
                 "Sunlight contains every colour. When it enters the air, tiny gas molecules scatter the shorter blue wavelengths much more strongly than the longer red ones.", "Blue scatters most", ""),
                (12, "host", "Noon is a short trip", "Show why the overhead sun makes the sky blue.",
                 "Animation: a ray travels a short straight path through the atmosphere to an observer at noon; blue arrows scatter toward the observer's eyes. Mara appears briefly at the side, pointing at the diagram.",
                 "At noon the sun is nearly overhead, so its light travels a fairly short path through the air. Plenty of blue light reaches your eyes from every direction — the sky looks blue.", "Noon · short path", "soft_chime"),
                (12, "host", "Sunset is a long trip", "Show that low-angle light loses blue along the path and leaves orange-red.",
                 "Animation: the Sun slides low along the horizon. The ray's path through the atmosphere becomes much longer; blue arrows scatter away, while warm red and orange arrows continue to the observer.",
                 "At sunset the sunlight comes in at a shallow angle and travels a much longer path through the atmosphere. Most of the blue is scattered away before it reaches you. What survives the trip? Orange and red.", "Sunset · long path", "soft_chime"),
                (16, "host", "Three ideas to keep", "Recap the mechanism and end with a simple real-world check.",
                 "Mara returns to the bright studio, standing beside three quick recap cards. She holds up the glass of water; the camera settles into a clear end-card with a call to action to look at the next clear sunset.",
                 "So three ideas: air scatters blue most, low sunlight travels farther, and longer red waves make it through. Next clear evening, look west — you will see the reason with your own eyes.", "Blue scatters · long path · red remains", "soft_chime"),
            ],
            music={"direction": "Warm minimal piano with airy pads; calm, curious and unobtrusive.", "volume": 0.09},
        ),
    },
    {
        "id": "builtin-general-product-demo", "category": "product", "subject": "general", "icon": "▣",
        "title": {"en": "Product Demo · Problem → Value → CTA", "zh": "Product Demo · 问题 → 价值 → 行动"},
        "subtitle": {"en": "A crisp 45-second product walkthrough with a relatable problem and three-step demo.", "zh": "45 秒产品演示：从真实痛点、三步上屏演示到明确行动。"},
        "description": {"en": "For SaaS, apps and physical products. Replace the sample product name and UI copy with your own verified claims.", "zh": "适合 SaaS、应用和实体产品。请替换示例产品名与界面文案，并核实所有性能声明。"},
        "tags": ["product demo", "SaaS", "app", "CTA"],
        "spec": _general_spec(
            subject="general", kind="product_demo", icon="▣",
            title={"en": "Product Demo · Problem → Value → CTA", "zh": "Product Demo · 问题 → 价值 → 行动"},
            subtitle={"en": "A crisp 45-second product walkthrough with a relatable problem and three-step demo.", "zh": "45 秒产品演示：从真实痛点、三步上屏演示到明确行动。"},
            description={"en": "For SaaS, apps and physical products. Replace the sample product name and UI copy with your own verified claims.", "zh": "适合 SaaS、应用和实体产品。请替换示例产品名与界面文案，并核实所有性能声明。"},
            tags=["product demo", "SaaS", "app", "CTA"],
            defaults={"topic": "Lumen Notes — capture ideas in ten seconds", "grade": "Busy teams and creators", "language": "en", "duration_sec": 45,
                      "objectives": "Show how Lumen Notes turns a messy thought into an organised note in three quick steps.", "style": "Modern desk, soft daylight, crisp UI screen recordings and clean graphic callouts.",
                      "must_include": "Show the product in use for at least half the video; end with a clear next step.", "source_notes": "Replace sample product, metrics and UI with verified client material."},
            cast=[_PRESENTER_CAST],
            beats=[
                (6, "presenter", "The messy idea problem", "Name a pain the viewer recognises immediately.",
                 "Alex at a wooden desk covered in sticky notes and open tabs, looking for one lost idea. Camera settles on a cluttered phone screen.",
                 "You have the idea in the shower, lose it at your desk, and spend ten minutes searching for a note you never made. There is a simpler way.", "Ideas vanish fast", ""),
                (9, "presenter", "Meet Lumen Notes", "Show the product and the promise in one clear statement.",
                 "Alex lifts a clean phone displaying the fictional Lumen Notes home screen, then turns it toward the camera. The interface is a simple, calm note timeline (rendered as clean screen graphics).",
                 "Meet Lumen Notes. One tap captures a thought by voice or text, and Lumen turns it into a tidy, searchable card in seconds.", "Lumen Notes", "soft_chime"),
                (8, "presenter", "Step 1 · Capture", "Show the fastest path from thought to saved input.",
                 "Close-up of a hand tapping the large circular capture button on the phone. A voice waveform travels across the screen; the spoken note appears as text.",
                 "Step one: tap capture and just talk. No folders, no forms — the raw idea is saved before it can disappear.", "1 · Tap & speak", ""),
                (8, "presenter", "Step 2 · Organise", "Demonstrate automatic structure and editability.",
                 "Clean UI view of the note card being sorted into a project stack, with tags sliding into place; Alex's hand drags one card to refine its tag.",
                 "Step two: Lumen suggests a title, tags and project. You stay in control and can change any of it with one drag.", "2 · Auto-organise", "soft_chime"),
                (6, "presenter", "Step 3 · Find it later", "Prove the retrieval value without unsupported claims.",
                 "Back at the desk: Alex types a phrase from the earlier voice note into search. The matching card appears instantly in a clean search view.",
                 "Step three: when you need that idea again, search the way you remember it. The right card is there in a moment.", "3 · Find it fast", ""),
                (8, "presenter", "Your next step", "Invite action with a low-pressure, concrete CTA.",
                 "Alex closes the laptop and faces the camera beside a clean end card reading “Try Lumen Notes”. Warm daylight, steady eye contact.",
                 "Capture the next idea before it disappears. Try Lumen Notes today — one tap is all it takes.", "Try Lumen Notes", "soft_chime"),
            ],
            music={"direction": "Modern light electronic pulse with soft piano; optimistic and efficient.", "volume": 0.09},
            accuracy=["Replace the fictional product name, screen UI, metrics and CTA with the client's verified materials.", "Do not invent performance statistics or customer testimonials."],
        ),
    },
    {
        "id": "builtin-general-social-ad", "category": "advertising", "subject": "general", "icon": "▶",
        "title": {"en": "Social Ad · 30s Vertical Spot", "zh": "Social Ad · 30 秒竖屏短片"},
        "subtitle": {"en": "9:16 hook → desire → benefit → call to action, built for mobile feeds.", "zh": "9:16 竖屏：3 秒钩子 → 渴望 → 利益点 → 行动号召。"},
        "description": {"en": "A short-form ad blueprint with a vertical 1080×1920 Format Lock. Swap in your product and approved claims.", "zh": "竖屏 1080×1920 格式锁定的短视频广告模板。请替换产品与已批准的宣传表述。"},
        "tags": ["ad", "social", "vertical 9:16", "30s"],
        "spec": _general_spec(
            subject="general", kind="social_ad", icon="▶",
            title={"en": "Social Ad · 30s Vertical Spot", "zh": "Social Ad · 30 秒竖屏短片"},
            subtitle={"en": "9:16 hook → desire → benefit → call to action, built for mobile feeds.", "zh": "9:16 竖屏：3 秒钩子 → 渴望 → 利益点 → 行动号召。"},
            description={"en": "A short-form ad blueprint with a vertical 1080×1920 Format Lock. Swap in your product and approved claims.", "zh": "竖屏 1080×1920 格式锁定的短视频广告模板。请替换产品与已批准的宣传表述。"},
            tags=["ad", "social", "vertical 9:16", "30s"],
            defaults={"topic": "Fizz & Co — make the ordinary sparkle", "grade": "Young urban professionals", "language": "en", "duration_sec": 30,
                      "objectives": "Create a memorable, upbeat 30-second vertical spot for a sparkling-water brand.", "style": "Sunny kitchen and rooftop, condensation on glass, lively macro shots, fresh pastel palette.",
                      "must_include": "3-second hook, visible product benefit, clear end card; no unsupported health claims.", "source_notes": ""},
            cast=[_ENERGETIC_CAST],
            beats=[
                (4, "lead", "Pattern interrupt", "Earn attention in the very first seconds with a sensory image.",
                 "Vertical macro shot: bright citrus slices drop into sparkling water in slow motion; bubbles rise quickly toward camera. A hand catches the glass against a sunny yellow kitchen.",
                 "Pssht. Hear that? That is ordinary water waking up.", "Pssht.", "soft_chime"),
                (5, "lead", "The ordinary afternoon", "Name a small everyday moment viewers know.",
                 "A young woman at a rooftop table with a plain glass of water, looking a little bored under the afternoon sun; same colourful outfit as the next scene.",
                 "Some afternoons need a tiny spark — without another sugary drink.", "A tiny spark?", ""),
                (8, "lead", "Product hero", "Make the product and its sensory benefit look irresistible.",
                 "Close-up of a cold can of fictional Fizz & Co with condensation; it opens with a crisp crack. Bright bubbles, fresh grapefruit and lime, sunlight bouncing off the can.",
                 "Fizz & Co turns simple sparkling water into a bright little ritual. Real fruit essence, lively bubbles, nothing heavy.", "Fizz & Co · Sparkling water", "soft_chime"),
                (6, "lead", "Benefit in real life", "Show the benefit through a relatable moment, not a list of claims.",
                 "Back on the rooftop, the woman takes a sip, smiles and leans back in the sun. Her friend reaches for a can; the scene feels light and social.",
                 "A crisp reset you can reach for any time of day. Just chill, crack, sip.", "Chill. Crack. Sip.", ""),
                (7, "lead", "Offer + call to action", "End with brand name, product and a clear next step.",
                 "Sunny end card in vertical format: the Fizz & Co can centered, fruit around it. Clean text overlay: “Make the ordinary sparkle.” Small line: “Find a store near you.”",
                 "Make the ordinary sparkle. Find Fizz & Co in the chilled aisle today.", "Make the ordinary sparkle.", "soft_chime"),
            ],
            music={"direction": "Upbeat indie-pop percussion, bright ukulele and handclaps; energetic and airy.", "volume": 0.16},
            format_override={"width": 1080, "height": 1920, "fps": 30},
            accuracy=["The brand, product and flavour are fictional samples. Replace them and only use approved claims (e.g. no added sugar only if verified).", "Ensure all music, product imagery and any person shown are properly licensed or consented."],
        ),
    },
    {
        "id": "builtin-general-documentary", "category": "story", "subject": "general", "icon": "◉",
        "title": {"en": "Mini Documentary · People & Place", "zh": "Mini Documentary · 人物与地方"},
        "subtitle": {"en": "Interview-led 2-minute story: place, memory, change and a quiet closing image.", "zh": "两分钟采访型小纪录片：地点、记忆、变化与安静的收束画面。"},
        "description": {"en": "A human story format for local history, community profiles and oral-history projects.", "zh": "人物与地方题材的叙事模板，适合本地历史、社区故事与口述史。"},
        "tags": ["documentary", "interview", "oral history", "120s"],
        "spec": _general_spec(
            subject="general", kind="mini_documentary", icon="◉",
            title={"en": "Mini Documentary · People & Place", "zh": "Mini Documentary · 人物与地方"},
            subtitle={"en": "Interview-led 2-minute story: place, memory, change and a quiet closing image.", "zh": "两分钟采访型小纪录片：地点、记忆、变化与安静的收束画面。"},
            description={"en": "A human story format for local history, community profiles and oral-history projects.", "zh": "人物与地方题材的叙事模板，适合本地历史、社区故事与口述史。"},
            tags=["documentary", "interview", "oral history", "120s"],
            defaults={"topic": "The last tram through our town", "grade": "General audience", "language": "en", "duration_sec": 120,
                      "objectives": "Preserve one resident's memory of the town's final tram line and connect it to how the neighbourhood changed.", "style": "Warm observational documentary; natural available light, quiet streets, gentle ambient sound, honest interview framing.",
                      "must_include": "On-location interview, at least one slower observational shot, no invented quotes or dates.", "source_notes": "Confirm names, dates and historical claims with the interviewee or local archive before publishing."},
            cast=[_INTERVIEWER_CAST, _CITIZEN_CAST],
            beats=[
                (15, "interviewer", "The street at dawn", "Open slowly in the place before anyone explains it.",
                 "Wide, quiet dawn shot of an ordinary town street with old tram rails still visible in the asphalt. A distant church bell; the camera walks slowly along the track's curve.",
                 "There is a line in the road that most people walk over without noticing. Mr. Chen has been looking at it for forty years.", "The last tram", ""),
                (20, "citizen", "First memory", "Let the interviewee introduce the tram through a sensory memory.",
                 "A seated interview in Mr. Chen's living room, soft window light, simple jacket. Cutaway to a blurred black-and-white archival photo of a tram (generated as a clearly stylised period illustration, no fake historical caption).",
                 "I was seven. You could hear it before you saw it — that low hum in the window glass. My mother would say the whole street was waking up with it, one bell at a time.", "Mr. Chen, resident", ""),
                (20, "interviewer", "Why it mattered", "Deepen why the tram was part of everyday life.",
                 "Slow observational sequence: a bakery counter, shoes on a wet sidewalk, a child's hand holding a paper ticket (illustrative, no digitised faces needed). Back to Mr. Chen listening.",
                 "It was not only transport, was it?", "Everyday ritual", "soft_chime"),
                (20, "citizen", "The last day", "Let the interviewee tell the specific moment of change with restraint.",
                 "Back to the interview: Mr. Chen pauses, looks toward the window. A quiet exterior of the empty depot at dusk. No reenactment with fake claims; let the voice carry the moment.",
                 "The last day, nobody made a speech. The driver wiped the front window, looked at us, and did the route one more time. Then the street sounded different. You only notice a sound when it is gone.", "The final route", ""),
                (20, "citizen", "What remains", "Connect memory to the present place without nostalgia clichés.",
                 "Present-day walk along the street: a café in the old station building, the rails still glinting by the kerb. Mr. Chen, in a coat, stands at the corner looking down the road.",
                 "The trams are gone, but the street still bends where they used to go. My granddaughter asks why the line is still painted there. I tell her: so we remember who moved through here.", "What stays", "soft_chime"),
                (25, "citizen", "A quiet closing", "Close with an image and a thought, leaving room for the viewer.",
                 "Golden-hour wide: Mr. Chen walks slowly beside the old rail line while ordinary life passes by. Hold the shot after the voice ends. Fade to a simple end card: “What sounds does your street remember?”",
                 "If you stand here when the evening bell rings, you can almost hear it. Not the tram — the town, still arriving.", "What does your place remember?", "soft_chime"),
            ],
            music={"direction": "Sparse felt piano, warm room tone and soft strings; slow, reflective, never dramatic.", "volume": 0.07},
            accuracy=["All interview quotes and dates are illustrative samples. Replace with verified transcript and archive material before calling it a documentary.", "Do not present generated archival imagery as authentic history without a clear label."],
        ),
    },
    {
        "id": "builtin-general-event-recap", "category": "events", "subject": "general", "icon": "◎",
        "title": {"en": "Event Recap · Energy in 45s", "zh": "Event Recap · 45 秒精彩回顾"},
        "subtitle": {"en": "Arrival → atmosphere → highlights → people → closing invitation.", "zh": "到场 → 氛围 → 高光 → 人物 → 下一站邀约。"},
        "description": {"en": "A fast, upbeat recap for conferences, markets, weddings, festivals or community gatherings.", "zh": "快节奏回顾模板，适合会议、市集、婚礼、节庆与社区活动。"},
        "tags": ["event", "recap", "travel", "45s"],
        "spec": _general_spec(
            subject="general", kind="event_recap", icon="◎",
            title={"en": "Event Recap · Energy in 45s", "zh": "Event Recap · 45 秒精彩回顾"},
            subtitle={"en": "Arrival → atmosphere → highlights → people → closing invitation.", "zh": "到场 → 氛围 → 高光 → 人物 → 下一站邀约。"},
            description={"en": "A fast, upbeat recap for conferences, markets, weddings, festivals or community gatherings.", "zh": "快节奏回顾模板，适合会议、市集、婚礼、节庆与社区活动。"},
            tags=["event", "recap", "travel", "45s"],
            defaults={"topic": "Harbour Makers' Market — a bright Saturday by the water", "grade": "General audience", "language": "en", "duration_sec": 45,
                      "objectives": "Make viewers feel the atmosphere of the market and want to come to the next one.", "style": "Bright handheld documentary energy, warm sunlight, natural colours, quick cuts that breathe, happy but not chaotic.",
                      "must_include": "The venue, three kinds of stalls or activities, real visitor energy, date/next-event call to action.", "source_notes": "Replace sample event details with the real event name, date and verified next date."},
            cast=[_ENERGETIC_CAST],
            beats=[
                (6, "lead", "Doors open", "Open with place and anticipation.",
                 "Sunrise over a waterfront, white market tents opening one by one. The lead walks through the entrance holding a tote bag, smiling at the stalls appearing.",
                 "Saturday, eight a.m. The harbour is waking up — and so is the Makers' Market.", "Harbour Makers' Market", ""),
                (9, "lead", "Colour and sound", "Show the sensory atmosphere with a fast montage.",
                 "Quick montage: hands arranging ceramics, steam rising from a coffee cup, a child pointing at paper lanterns, a musician tuning a guitar. Natural warm light, lively handheld movement.",
                 "Ceramics still warm from the kiln, coffee, tiny lanterns, a guitar tuning up. Every stall has a person who made the thing you are holding.", "Made by hand, right here", "soft_chime"),
                (10, "lead", "Things to try", "Preview the range of activities in three fast beats.",
                 "Three short vignettes: a visitor trying block printing on a tote bag; friends laughing over street food at a picnic table; a potter guiding a teenager's hands on a wheel.",
                 "Print your own tote. Share a table by the water. Try the wheel with a local potter — no experience needed, only curiosity.", "Try something new", ""),
                (10, "lead", "The people", "Show connection and belonging through faces and gestures.",
                 "Portraits in motion: a maker hands a wrapped bowl to a visitor; two neighbours exchange numbers; the lead shares a toast with volunteers. Faces are warm and naturally smiling.",
                 "The best thing at the market is not on a stall. It is the pause, the hello, the 'I made this for you'.", "Find your people", ""),
                (10, "lead", "Next Saturday", "Close with an inviting, specific end card.",
                 "Golden-hour wide of the harbour with people packing up slowly, then the lead turns to camera with a smile. Clean end card with fictional sample next date and location to be replaced.",
                 "We are back by the water next Saturday. Come early, bring a friend, and leave with something made by hand.", "Next market · Saturday · Harbour Square", "soft_chime"),
            ],
            music={"direction": "Bright acoustic guitar, claps and warm indie-folk percussion; feel-good and light.", "volume": 0.15},
            accuracy=["Replace sample venue, date and next-event details with confirmed information.", "Obtain consent from identifiable attendees before publishing close-ups."],
        ),
    },
]
TEMPLATE_DEFS.extend(GENERAL_TYPE_DEFS)


def builtin_template_defs() -> list[dict]:
    return copy.deepcopy(TEMPLATE_DEFS)


def subject_name(subject: str, lang: str = "en") -> str:
    return (SUBJECT_LABELS.get(subject) or SUBJECT_LABELS["general"]).get(lang, subject)


def question_label(question: dict, lang: str = "en") -> str:
    label = question.get("label")
    if isinstance(label, dict):
        return label.get(lang) or label.get("en") or next(iter(label.values()), "")
    return str(label or question.get("id") or "")


def defaults_for(lang: str, template_id: str) -> dict:
    """Return friendly default brief values for a new project."""
    for entry in TEMPLATE_DEFS:
        if entry["id"] == template_id:
            return copy.deepcopy(entry["spec"].get("defaults") or {})
    return {
        "topic": "My first Video Studio project", "grade": "General", "language": "en" if lang == "en" else "zh-CN",
        "duration_sec": 60, "objectives": "", "style": "", "must_include": "", "source_notes": "",
    }
