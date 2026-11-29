"""Seed the psychodiagnostics library.

Creates a ready, published stress test (PSS-10) and drafts of the methodologies from
Farida's dissertation (Hall, EmIn, Boyko). Drafts have their scales but no questions yet:
add the questions and result bands in the admin, then publish. Existing items are never overwritten.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from diagnostics.models import Band, Methodology, Question, Scale

LANGS = ("uz", "kaa", "ru", "en")


def tr(obj, field, values):
    for lang, value in zip(LANGS, values):
        setattr(obj, f"{field}_{lang}", value)


PSS = {
    "slug": "pss-10-stress",
    "area": "stress",
    "icon": "🌡️",
    "color": "sunset",
    "minutes": 5,
    "order": 1,
    "method_author": "S. Cohen, T. Kamarck, R. Mermelstein (1983)",
    "sources": "Cohen S., Kamarck T., Mermelstein R. A global measure of perceived stress // Journal of Health and Social Behavior. 1983. 24(4). P. 385–396.\n"
               "Cohen S., Williamson G. Perceived stress in a probability sample of the United States. 1988.",
    "title": ("Stress darajasi (PSS-10)", "Stress dárejesi (PSS-10)", "Уровень стресса (PSS-10)", "Perceived stress level (PSS-10)"),
    "summary": (
        "Oxirgi bir oyda hayotingiz qanchalik og‘ir va nazoratsiz tuyulganini o‘lchaydi.",
        "Sońǵı bir ayda turmısıńız qanshelli awır hám qadaǵalawsız sezilgenin ólsheydi.",
        "Измеряет, насколько напряжённой и неподконтрольной казалась жизнь за последний месяц.",
        "Measures how stressful and uncontrollable life has felt during the last month.",
    ),
    "instruction": (
        "Savollar oxirgi bir oydagi his-tuyg‘u va fikrlaringiz haqida. Har biri uchun qanchalik tez-tez shunday bo‘lganini belgilang.",
        "Sorawlar sońǵı bir aydaǵı sezim hám pikirlerińiz haqqında. Hár biri ushın qanshelli jiyi solay bolǵanın belgileń.",
        "Вопросы касаются ваших чувств и мыслей за последний месяц. Отметьте, как часто это происходило.",
        "The questions ask about your feelings and thoughts during the last month. Mark how often each happened.",
    ),
    "options": (
        "Hech qachon | 0\nDeyarli hech qachon | 1\nBa’zan | 2\nAnchagina tez-tez | 3\nJuda tez-tez | 4",
        "Hesh qashan | 0\nDerlik hesh qashan | 1\nGeyde | 2\nBirqansha jiyi | 3\nJúdá jiyi | 4",
        "Никогда | 0\nПочти никогда | 1\nИногда | 2\nДовольно часто | 3\nОчень часто | 4",
        "Never | 0\nAlmost never | 1\nSometimes | 2\nFairly often | 3\nVery often | 4",
    ),
    # (uz, kaa, ru, en, reverse)
    "questions": [
        ("Kutilmagan voqea sababli xafa bo‘ldingizmi?", "Kútilmegen waqıya sebepli renjidińiz be?", "Как часто вы расстраивались из-за чего-то неожиданного?", "How often have you been upset because of something that happened unexpectedly?", False),
        ("Hayotingizdagi muhim narsalarni nazorat qila olmayotgandek his qildingizmi?", "Turmısıńızdaǵı áhmiyetli nárselerdi qadaǵalay almay atırǵanday sezdińiz be?", "Как часто вам казалось, что вы не можете контролировать важные вещи в жизни?", "How often have you felt that you were unable to control the important things in your life?", False),
        ("Asabiylashib, «stress»ni his qildingizmi?", "Asabiylesip, «stress»ti sezdińiz be?", "Как часто вы нервничали и чувствовали «стресс»?", "How often have you felt nervous and stressed?", False),
        ("Shaxsiy muammolaringizni hal qila olishingizga ishonch his qildingizmi?", "Jeke máselelerińizdi sheshe alatuǵınıńızǵa isenim sezdińiz be?", "Как часто вы были уверены в своей способности справиться с личными проблемами?", "How often have you felt confident about your ability to handle your personal problems?", True),
        ("Ishlaringiz o‘zingiz xohlagandek ketayotganini his qildingizmi?", "Islerińiz ózińiz qálegendey baratırǵanın sezdińiz be?", "Как часто вы чувствовали, что всё идёт так, как вы хотите?", "How often have you felt that things were going your way?", True),
        ("Qilishingiz kerak bo‘lgan barcha ishlarga ulgurmayotganingizni sezdingizmi?", "Islewińiz kerek bolǵan barlıq islerge úlgermey atırǵanıńızdı sezdińiz be?", "Как часто вы обнаруживали, что не можете справиться со всем, что нужно сделать?", "How often have you found that you could not cope with all the things that you had to do?", False),
        ("Hayotingizdagi asabiylashtiruvchi narsalarni nazorat qila oldingizmi?", "Turmısıńızdaǵı asabiylendiretuǵın nárselerdi qadaǵalay aldıńız ba?", "Как часто вам удавалось справляться с раздражителями в жизни?", "How often have you been able to control irritations in your life?", True),
        ("Vaziyatni to‘liq boshqarayotgandek his qildingizmi?", "Jaǵdaydı tolıq basqarıp atırǵanday sezdińiz be?", "Как часто вы чувствовали, что владеете ситуацией?", "How often have you felt that you were on top of things?", True),
        ("Nazoratingizdan tashqaridagi narsalar sababli jahlingiz chiqdimi?", "Qadaǵalawıńızdan tısqarıdaǵı nárseler sebepli ashıwıńız keldi me?", "Как часто вы злились из-за того, что было вне вашего контроля?", "How often have you been angered because of things that were outside of your control?", False),
        ("Qiyinchiliklar shunchalik ko‘payib ketdiki, ularni yengib o‘ta olmaysiz deb his qildingizmi?", "Qıyınshılıqlar sonshelli kóbeyip kettiki, olardı jeńip óte almaysız dep sezdińiz be?", "Как часто вам казалось, что трудностей накопилось так много, что их не преодолеть?", "How often have you felt difficulties were piling up so high that you could not overcome them?", False),
    ],
    "bands": [
        (0, 13, "high",
         ("Past stress", "Tómen stress", "Низкий стресс", "Low stress"),
         ("Siz kundalik bosimni yaxshi boshqaryapsiz. Dam olish, uyqu va yaqinlar bilan muloqotni saqlab qoling.",
          "Siz kúndelikli basımdı jaqsı basqarıp atırsız. Dem alıw, uyqı hám jaqınlar menen qarım-qatnastı saqlap qalıń.",
          "Вы хорошо справляетесь с повседневным давлением. Сохраняйте режим отдыха, сна и общения с близкими.",
          "You are coping well with everyday pressure. Keep your rest, sleep and time with close people.")),
        (14, 26, "mid",
         ("O‘rtacha stress", "Ortasha stress", "Умеренный стресс", "Moderate stress"),
         ("Stress sezilarli. Nafas mashqlari, jismoniy faollik va vazifalarni rejalashtirish yordam beradi. Holat uzoq davom etsa, psixolog bilan gaplashing.",
          "Stress sezilerli. Dem alıw shınıǵıwları, deneli háreket hám wazıypalardı rejelestiriw járdem beredi. Jaǵday uzaq dawam etse, psixolog penen sóylesiń.",
          "Стресс заметен. Помогут дыхательные упражнения, физическая активность и планирование дел. Если состояние держится долго, поговорите с психологом.",
          "Stress is noticeable. Breathing exercises, physical activity and planning your tasks help. If it lasts long, talk to a psychologist.")),
        (27, 40, "low",
         ("Yuqori stress", "Joqarı stress", "Высокий стресс", "High stress"),
         ("Stress darajasi yuqori. O‘zingizga g‘amxo‘rlik qiling va psixolog bilan maslahatlashing: bu bilan yolg‘iz kurashish shart emas.",
          "Stress dárejesi joqarı. Ózińizge ǵamxorlıq etiń hám psixolog penen másláhátlesiń: bunıń menen jalǵız gúresiw shárt emes.",
          "Уровень стресса высокий. Позаботьтесь о себе и обратитесь к психологу: справляться с этим в одиночку не обязательно.",
          "Your stress level is high. Take care of yourself and talk to a psychologist: you do not have to cope with it alone.")),
    ],
}

DRAFTS = [
    {
        "slug": "hall-emotional-intelligence",
        "area": "ei", "icon": "💜", "color": "violet", "minutes": 10, "order": 2,
        "method_author": "N. Hall",
        "title": ("Emotsional intellekt (N. Xoll metodikasi)", "Emocional intellekt (N. Xoll metodikası)", "Эмоциональный интеллект (методика Н. Холла)", "Emotional intelligence (N. Hall)"),
        "summary": ("Emotsiyalarni anglash va boshqarish qobiliyatini 5 shkala bo‘yicha baholaydi.", "Emociyalardı ańlaw hám basqarıw qábiletin 5 shkala boyınsha bahalaydı.", "Оценивает способность понимать эмоции и управлять ими по 5 шкалам.", "Assesses the ability to understand and manage emotions on 5 scales."),
        "scales": [
            ("Emotsional xabardorlik", "Emocional xabardarlıq", "Эмоциональная осведомлённость", "Emotional awareness"),
            ("O‘z emotsiyalarini boshqarish", "Óz emociyaların basqarıw", "Управление своими эмоциями", "Managing one's emotions"),
            ("O‘zini motivatsiya qilish", "Ózin motivaciyalaw", "Самомотивация", "Self-motivation"),
            ("Empatiya", "Empatiya", "Эмпатия", "Empathy"),
            ("Boshqalarning emotsiyalarini tanish", "Basqalardıń emociyaların tanıw", "Распознавание эмоций других людей", "Recognising other people's emotions"),
        ],
    },
    {
        "slug": "emin-lyusin",
        "area": "ei", "icon": "🧠", "color": "ocean", "minutes": 15, "order": 3,
        "method_author": "D. V. Lyusin",
        "title": ("«EmIn» so‘rovnomasi (D. V. Lyusin)", "«EmIn» sorawnaması (D. V. Lyusin)", "Опросник «ЭмИн» (Д. В. Люсин)", "EmIn questionnaire (D. Lyusin)"),
        "summary": ("Shaxslararo va ichki emotsional intellektni o‘lchaydi.", "Shaxslar aralıq hám ishki emocional intellektti ólsheydi.", "Измеряет межличностный и внутриличностный эмоциональный интеллект.", "Measures interpersonal and intrapersonal emotional intelligence."),
        "scales": [
            ("Shaxslararo emotsional intellekt", "Shaxslar aralıq emocional intellekt", "Межличностный ЭИ", "Interpersonal EI"),
            ("Ichki emotsional intellekt", "Ishki emocional intellekt", "Внутриличностный ЭИ", "Intrapersonal EI"),
            ("Emotsiyalarni tushunish", "Emociyalardı túsiniw", "Понимание эмоций", "Understanding emotions"),
            ("Emotsiyalarni boshqarish", "Emociyalardı basqarıw", "Управление эмоциями", "Managing emotions"),
        ],
    },
    {
        "slug": "boyko-empathy-level",
        "area": "empathy", "icon": "🤝", "color": "rose", "minutes": 10, "order": 4,
        "method_author": "V. V. Boyko",
        "title": ("Empatiya darajasini aniqlash (V. V. Boyko)", "Empatiya dárejesin anıqlaw (V. V. Boyko)", "Диагностика уровня эмпатии (В. В. Бойко)", "Level of empathy (V. Boyko)"),
        "summary": ("Empatiyaning 6 kanali bo‘yicha boshqalarni his qilish qobiliyatini baholaydi.", "Empatiyanıń 6 kanalı boyınsha basqalardı sezim qábiletin bahalaydı.", "Оценивает способность к сопереживанию по 6 каналам эмпатии.", "Assesses the capacity for empathy across 6 channels."),
        "scales": [
            ("Ratsional kanal", "Racional kanal", "Рациональный канал", "Rational channel"),
            ("Emotsional kanal", "Emocional kanal", "Эмоциональный канал", "Emotional channel"),
            ("Intuitiv kanal", "Intuitiv kanal", "Интуитивный канал", "Intuitive channel"),
            ("Empatiyaga yordam beruvchi ustanovkalar", "Empatiyaǵa járdem beretuǵın ustanovkalar", "Установки, способствующие эмпатии", "Attitudes that support empathy"),
            ("Kirib boruvchi qobiliyat", "Kirip barıwshı qábilet", "Проникающая способность", "Penetrating ability"),
            ("Identifikatsiya", "Identifikaciya", "Идентификация", "Identification"),
        ],
    },
]


class Command(BaseCommand):
    help = "Create the psychodiagnostics library (PSS-10 + drafts of the dissertation methodologies)."

    @transaction.atomic
    def handle(self, *args, **options):
        created = 0
        if not Methodology.objects.filter(slug=PSS["slug"]).exists():
            m = self._methodology(PSS, published=True)
            tr(m, "instruction", PSS["instruction"])
            tr(m, "default_options", PSS["options"])
            m.save()
            for i, (*texts, reverse) in enumerate(PSS["questions"], start=1):
                q = Question(methodology=m, order=i, reverse=reverse)
                tr(q, "text", texts)
                q.save()
            for lo, hi, level, labels, texts in PSS["bands"]:
                b = Band(methodology=m, min_score=lo, max_score=hi, level=level)
                tr(b, "label", labels)
                tr(b, "text", texts)
                b.save()
            created += 1
        for data in DRAFTS:
            if Methodology.objects.filter(slug=data["slug"]).exists():
                continue
            m = self._methodology(data, published=False)
            m.save()
            for i, titles in enumerate(data["scales"], start=1):
                s = Scale(methodology=m, order=i)
                tr(s, "title", titles)
                s.save()
            created += 1
        self.stdout.write(self.style.SUCCESS(f"Diagnostics: {created} methodologies created."))

    def _methodology(self, data, published):
        m = Methodology(
            slug=data["slug"], area=data["area"], icon=data["icon"], color=data["color"],
            minutes=data["minutes"], order=data["order"], method_author=data["method_author"],
            sources=data.get("sources", ""), is_published=published,
        )
        tr(m, "title", data["title"])
        tr(m, "summary", data["summary"])
        return m
