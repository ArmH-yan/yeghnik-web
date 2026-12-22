"""Seed the catalogue with what the website shows today (src/i18n/*.ts). Safe to run more than once."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AppSetting, CarePlan, CarePlanI18n, Package, PackageI18n, PackageMilestoneTemplate, Service, SiteSetting
from .workhours import DEFAULT_WORKING_HOURS

PACKAGES = [
    {
        "slug": "business-digitization", "price": 500_00, "highlighted": False,
        "en": ("Business Digitization", "For businesses taking their first step off paper.",
               ["Website or customer portal", "Basic database", "Automated forms", "Simple reporting",
                "Basic integrations"]),
        "hy": ("Բիզնեսի թվայնացում", "Նրանց համար, ովքեր առաջին քայլն են անում թղթից դեպի թվային։",
               ["Կայք կամ հաճախորդի պորտալ", "Հիմնական տվյալների բազա", "Ավտոմատ ձևեր", "Պարզ հաշվետվություններ",
                "Հիմնական ինտեգրացիաներ"]),
        "ru": ("Цифровизация бизнеса", "Для тех, кто делает первый шаг от бумаги.",
               ["Сайт или клиентский портал", "Базовая база данных", "Автоматические формы", "Простая отчётность",
                "Базовые интеграции"]),
    },
    {
        "slug": "business-automation", "price": 2_000_00, "highlighted": True,
        "en": ("Business Automation", "For businesses with operations that already hurt.",
               ["Custom management application", "Workflow automation", "API integrations", "Roles & permissions",
                "Operational dashboards"]),
        "hy": ("Բիզնեսի ավտոմատացում", "Բիզնեսների համար, որտեղ գործառնական խնդիրներն արդեն խանգարում են։",
               ["Անհատական կառավարման համակարգ", "Գործընթացների ավտոմատացում", "API ինտեգրացիաներ",
                "Դերեր և թույլտվություններ", "Գործառնական վահանակներ"]),
        "ru": ("Автоматизация бизнеса", "Для бизнеса, где операционные проблемы уже мешают.",
               ["Индивидуальная система управления", "Автоматизация процессов", "API-интеграции",
                "Роли и права доступа", "Операционные дашборды"]),
    },
    {
        "slug": "enterprise-systems", "price": 8_000_00, "highlighted": False,
        "en": ("Enterprise Systems", "For multi-location, multi-team operations.",
               ["Multi-module ERP", "Multiple locations", "Advanced integrations", "Data migration",
                "Custom reporting"]),
        "hy": ("Կորպորատիվ համակարգեր", "Բազմաթիվ մասնաճյուղերով և թիմերով ընկերությունների համար։",
               ["Բազմամոդուլ ERP", "Մի քանի մասնաճյուղ", "Բարդ ինտեգրացիաներ", "Տվյալների միգրացիա",
                "Անհատական հաշվետվություններ"]),
        "ru": ("Корпоративные системы", "Для нескольких филиалов и команд.",
               ["Многомодульная ERP", "Несколько филиалов", "Сложные интеграции", "Миграция данных",
                "Индивидуальная отчётность"]),
    },
]  # fmt: skip

# Mirrors the site's payment terms: 30% at start · 40% at milestone · 30% at acceptance.
DEFAULT_MILESTONES = [("Discovery and pilot", 30), ("Build", 40), ("Handover and acceptance", 30)]

# Response targets are working hours, 48 / 24 / 8 until confirmed (spec open question 2).
CARE_PLANS = [
    {"slug": "basic", "price": 75_00, "target": 48,
     "en": ("Basic", "Backups, monitoring, basic support"),
     "hy": ("Հիմնական", "Պահուստավորում, մոնիթորինգ, հիմնական աջակցություն"),
     "ru": ("Базовая", "Бэкапы, мониторинг, базовая поддержка")},
    {"slug": "standard", "price": 150_00, "target": 24,
     "en": ("Standard", "Plus bug fixes and assistance"),
     "hy": ("Ստանդարտ", "Գումարած սխալների ուղղում և օգնություն"),
     "ru": ("Стандарт", "Плюс исправления ошибок и помощь")},
    {"slug": "advanced", "price": 300_00, "target": 8,
     "en": ("Advanced", "Priority support + development hours"),
     "hy": ("Ընդլայնված", "Առաջնահերթ աջակցություն + մշակման ժամեր"),
     "ru": ("Расширенная", "Приоритет + часы разработки")},
]  # fmt: skip

# Options on the website's contact form. src/i18n/*.ts (form.services) holds the same list as a fallback.
SERVICES = [
    ("wms", "Warehouse & inventory (WMS)", "Պահեստ և հաշվառում (WMS)", "Склад и учёт запасов (WMS)"),
    ("crm", "CRM & sales", "CRM և վաճառք", "CRM и продажи"),
    ("erp", "ERP system", "ERP համակարգ", "ERP-система"),
    ("automation", "Automation & integrations", "Ավտոմատացում և ինտեգրացիաներ", "Автоматизация и интеграции"),
    ("dashboards", "Dashboards & reports", "Վահանակներ և հաշվետվություններ", "Дашборды и отчёты"),
    ("website", "Website", "Կայք", "Сайт"),
    ("online-store", "Online store", "Առցանց խանութ", "Интернет-магазин"),
    ("customer-portal", "Customer portal", "Հաճախորդների պորտալ", "Клиентский портал"),
    ("not-sure", "Not sure yet", "Դեռ վստահ չեմ", "Пока не знаю"),
]

# The placeholders in src/site.config.ts, until the real values are decided.
SITE_SETTINGS = {
    "contact": {"email": "contact@yeghnik.com", "phone": None, "booking_url": "mailto:contact@yeghnik.com", "social": {}},
}


def seed_catalogue(db: Session) -> list[str]:
    done = []
    for i, p in enumerate(PACKAGES):
        if db.scalar(select(Package).where(Package.slug == p["slug"])):
            continue
        pkg = Package(slug=p["slug"], price_from_cents=p["price"], is_published=True,
                      is_highlighted=p["highlighted"], sort=i)  # fmt: skip
        for lang in ("en", "hy", "ru"):
            name, short, features = p[lang]
            pkg.i18n.append(PackageI18n(lang=lang, name=name, short=short, features=features))
        for j, (title, pct) in enumerate(DEFAULT_MILESTONES):
            pkg.milestones.append(PackageMilestoneTemplate(title=title, pct_of_price=pct, sort=j))
        db.add(pkg)
        done.append(f"package {p['slug']}")
    for i, c in enumerate(CARE_PLANS):
        if db.scalar(select(CarePlan).where(CarePlan.slug == c["slug"])):
            continue
        plan = CarePlan(slug=c["slug"], price_month_cents=c["price"], response_target_h=c["target"],
                        included_dev_h=0, is_published=True, sort=i)  # fmt: skip
        for lang in ("en", "hy", "ru"):
            name, body = c[lang]
            plan.i18n.append(CarePlanI18n(lang=lang, name=name, body=body))
        db.add(plan)
        done.append(f"care plan {c['slug']}")
    for i, (slug, en, hy, ru) in enumerate(SERVICES):
        if db.scalar(select(Service).where(Service.slug == slug)):  # also when removed in the admin: stays removed
            continue
        db.add(Service(slug=slug, name={"en": en, "hy": hy, "ru": ru}, is_published=True, sort=i))
        done.append(f"service {slug}")
    for key, value in SITE_SETTINGS.items():
        if db.get(SiteSetting, key) is None:
            db.add(SiteSetting(key=key, value=value))
            done.append(f"site setting {key}")
    if db.get(AppSetting, "working_hours") is None:
        db.add(AppSetting(key="working_hours", value=DEFAULT_WORKING_HOURS))
        done.append("working hours")
    db.commit()
    return done
