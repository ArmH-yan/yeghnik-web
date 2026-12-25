"""Seed the catalogue with what the website shows today (src/i18n/*.ts). Safe to run more than once."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import utcnow
from .models import AppSetting, CarePlan, CarePlanI18n, Package, PackageI18n, PackageMilestoneTemplate, Service, SiteSetting
from .workhours import DEFAULT_WORKING_HOURS

PACKAGES = [
    {
        "slug": "website-portal", "price": 500_00,
        "en": ("Website or portal", "A front door for your customers.",
               ["Company website or customer portal", "Order and booking forms", "Basic database", "Simple reporting"]),
        "hy": ("Կայք կամ պորտալ", "Ձեր հաճախորդների առաջին հանդիպումը ձեզ հետ։",
               ["Ընկերության կայք կամ հաճախորդների պորտալ", "Պատվերի և ամրագրման ձևեր", "Հիմնական տվյալների բազա",
                "Պարզ հաշվետվություններ"]),
        "ru": ("Сайт или портал", "Первая встреча клиента с вашей компанией.",
               ["Сайт компании или клиентский портал", "Формы заказа и бронирования", "Базовая база данных",
                "Простая отчётность"]),
    },
    {
        "slug": "crm", "price": 2_000_00,
        "en": ("CRM", "For sales teams that lose leads and follow-ups.",
               ["Leads and sales pipeline", "Tasks and reminders", "Roles & permissions", "Sales dashboard"]),
        "hy": ("CRM", "Վաճառքի թիմերի համար, որոնք կորցնում են հայտեր և հիշեցումներ։",
               ["Հայտեր և վաճառքի փուլեր", "Առաջադրանքներ և հիշեցումներ", "Դերեր և թույլտվություններ",
                "Վաճառքի վահանակ"]),
        "ru": ("CRM", "Для отделов продаж, где теряются заявки.",
               ["Заявки и воронка продаж", "Задачи и напоминания", "Роли и права доступа", "Дашборд продаж"]),
    },
    {
        "slug": "wms", "price": 2_000_00,
        "en": ("Warehouse (WMS)", "For stock that never matches the spreadsheet.",
               ["One or more warehouses", "Incoming and outgoing goods", "Full stock history", "Low-stock alerts"]),
        "hy": ("Պահեստ (WMS)", "Երբ մնացորդը երբեք չի համընկնում աղյուսակի հետ։",
               ["Մեկ կամ մի քանի պահեստ", "Ապրանքների մուտք և ելք", "Մնացորդի ամբողջական պատմություն",
                "Ծանուցումներ քիչ մնացորդի մասին"]),
        "ru": ("Склад (WMS)", "Когда остатки никогда не сходятся с таблицей.",
               ["Один или несколько складов", "Приход и расход товаров", "Полная история остатков",
                "Уведомления о низком остатке"]),
    },
    {
        "slug": "erp", "price": 8_000_00,
        "en": ("ERP", "For several departments or locations in one system.",
               ["Several connected modules", "Multiple locations", "Integrations and data migration",
                "Custom reporting"]),
        "hy": ("ERP", "Մի քանի բաժին կամ մասնաճյուղ՝ մեկ համակարգում։",
               ["Մի քանի փոխկապակցված մոդուլ", "Մի քանի մասնաճյուղ", "Ինտեգրացիաներ և տվյալների միգրացիա",
                "Անհատական հաշվետվություններ"]),
        "ru": ("ERP", "Несколько отделов или филиалов в одной системе.",
               ["Несколько связанных модулей", "Несколько филиалов", "Интеграции и миграция данных",
                "Индивидуальная отчётность"]),
    },
]  # fmt: skip

# The offer before 2026-12-26. Archived once, when the systems above are first added to an existing database.
RETIRED_PACKAGES = ("business-digitization", "business-automation", "enterprise-systems")

# Mirrors the site's payment terms: 30% at start · 40% at milestone · 30% at acceptance.
DEFAULT_MILESTONES = [("Discovery and pilot", 30), ("Build", 40), ("Handover and acceptance", 30)]

# Hosting is the only monthly plan on the website. The support plans stay in the catalogue, unpublished, to offer larger
# clients privately. Response targets are working hours, unconfirmed (spec open question 2).
CARE_PLANS = [
    {"slug": "hosting", "price": 10_00, "target": 48, "published": True,
     "en": ("Hosting", "Server space, SSL, daily backups, uptime monitoring and security updates"),
     "hy": ("Հոսթինգ", "Տեղ սերվերում, SSL, ամենօրյա պահուստավորում, աշխատանքի մոնիթորինգ և անվտանգության թարմացումներ"),
     "ru": ("Хостинг", "Место на сервере, SSL, ежедневные бэкапы, мониторинг доступности и обновления безопасности")},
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
    first_run_of_offer = db.scalar(select(CarePlan).where(CarePlan.slug == "hosting")) is None
    if first_run_of_offer:
        for old in db.scalars(select(Package).where(Package.slug.in_(RETIRED_PACKAGES), Package.deleted_at.is_(None))):
            old.is_published, old.deleted_at = False, utcnow()
            done.append(f"archived package {old.slug}")
        for old in db.scalars(select(CarePlan).where(CarePlan.is_published.is_(True))):
            old.is_published = False
            done.append(f"unpublished care plan {old.slug}")
    for i, p in enumerate(PACKAGES):
        if db.scalar(select(Package).where(Package.slug == p["slug"])):
            continue
        pkg = Package(slug=p["slug"], price_from_cents=p["price"], is_published=True,
                      is_highlighted=False, sort=i)  # fmt: skip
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
                        included_dev_h=0, is_published=c.get("published", False), sort=i)  # fmt: skip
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
