/* Static reference snapshots for S3.1; no browser strategy calculation. New scenario catalogue: PR #12, de9b7727fc18d97eae42a648e4057aa66108933a. Plans: docs/SCENARIOS.md (A/B only). */
const S3Fixtures={
  "week-01": {
    "run_id": "DEMO-S2",
    "revision": 0,
    "status": "open",
    "rules_version": "2.0",
    "scenario": {
      "id": "week-01",
      "title": "Контрольний тиждень",
      "event": "Потрібно виконати навчальні, наукові та консультаційні завдання за обмежених ресурсів.",
      "budget": 14,
      "windows": [
        1
      ],
      "staff": [
        {
          "id": "P1",
          "name": "Професорка з ШІ",
          "capacity": {
            "1": 8
          }
        },
        {
          "id": "P2",
          "name": "Доцент з моделювання",
          "capacity": {
            "1": 8
          }
        },
        {
          "id": "P3",
          "name": "Викладачка Python",
          "capacity": {
            "1": 6
          }
        },
        {
          "id": "P4",
          "name": "Викладач баз даних",
          "capacity": {
            "1": 6
          }
        },
        {
          "id": "P5",
          "name": "Асистентка з аналітики",
          "capacity": {
            "1": 4
          }
        }
      ],
      "tasks": [
        {
          "id": "C1",
          "title": "Оновити курс з основ ШІ",
          "area": "teaching",
          "hours": 6,
          "cost": 2,
          "eligible": [
            "P1",
            "P3"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "C2",
          "title": "Оновити курс з моделювання",
          "area": "teaching",
          "hours": 6,
          "cost": 2,
          "eligible": [
            "P2",
            "P4"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "C3",
          "title": "Підготувати практикум Python",
          "area": "teaching",
          "hours": 4,
          "cost": 2,
          "eligible": [
            "P3",
            "P4"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "C4",
          "title": "Підготувати лабораторну з SQL",
          "area": "teaching",
          "hours": 4,
          "cost": 1,
          "eligible": [
            "P4",
            "P5"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "R1",
          "title": "Провести дослід із навчанням з підкріпленням",
          "area": "research",
          "hours": 8,
          "cost": 5,
          "eligible": [
            "P1",
            "P2"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "R2",
          "title": "Побудувати модель навантаження",
          "area": "research",
          "hours": 6,
          "cost": 4,
          "eligible": [
            "P2",
            "P3"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "R3",
          "title": "Проаналізувати набір даних",
          "area": "research",
          "hours": 4,
          "cost": 3,
          "eligible": [
            "P4",
            "P5"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "M1",
          "title": "Проконсультувати аспіранта А",
          "area": "mentoring",
          "hours": 2,
          "cost": 1,
          "eligible": [
            "P1",
            "P3"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "M2",
          "title": "Проконсультувати аспірантку Б",
          "area": "mentoring",
          "hours": 2,
          "cost": 1,
          "eligible": [
            "P2",
            "P5"
          ],
          "due": 1,
          "priority": true
        }
      ]
    },
    "proposals": [
      {
        "plan_id": "A",
        "title": "Спочатку навчання",
        "reason": "Курси → консультації → дослідження",
        "assignments": [
          {
            "task_id": "C1",
            "staff_id": "P1",
            "window": 1
          },
          {
            "task_id": "C2",
            "staff_id": "P2",
            "window": 1
          },
          {
            "task_id": "C3",
            "staff_id": "P3",
            "window": 1
          },
          {
            "task_id": "C4",
            "staff_id": "P4",
            "window": 1
          },
          {
            "task_id": "R3",
            "staff_id": "P5",
            "window": 1
          },
          {
            "task_id": "M1",
            "staff_id": "P1",
            "window": 1
          },
          {
            "task_id": "M2",
            "staff_id": "P2",
            "window": 1
          }
        ],
        "notes": [
          {
            "task_id": "R1",
            "staff_id": null,
            "code": "hours_exceeded",
            "text": "P1 і P2 не мають вільних годин."
          },
          {
            "task_id": "R2",
            "staff_id": null,
            "code": "hours_exceeded",
            "text": "P2: 0 год, P3: 2 год; потрібно 6."
          },
          {
            "task_id": "R3",
            "staff_id": "P4",
            "code": "hours_exceeded",
            "text": "P4: 2 год резерву; потрібно 4. На відмові бюджет не списано."
          },
          {
            "task_id": "R3",
            "staff_id": "P5",
            "code": "accepted",
            "text": "P5 приймає R3: 4 год, 3 із 5 доступних од. Залишок бюджету 2."
          }
        ],
        "metrics": {
          "spent": 12,
          "hours": {
            "P1": {
              "1": 8
            },
            "P2": {
              "1": 8
            },
            "P3": {
              "1": 4
            },
            "P4": {
              "1": 4
            },
            "P5": {
              "1": 4
            }
          },
          "completed": {
            "teaching": 4,
            "research": 1,
            "mentoring": 2
          },
          "priority_total": 9,
          "priority_assigned": 7,
          "priority_ontime": 7,
          "late": [],
          "deferred": [
            "R1",
            "R2"
          ],
          "qualified_count": 7,
          "overloaded_count": 0,
          "spread_pp": 33.33333333333333,
          "groups": {},
          "grant_ready": null
        }
      },
      {
        "plan_id": "B",
        "title": "Спочатку наука",
        "reason": "Дослідження → консультації → курси",
        "assignments": [
          {
            "task_id": "R1",
            "staff_id": "P1",
            "window": 1
          },
          {
            "task_id": "R2",
            "staff_id": "P2",
            "window": 1
          },
          {
            "task_id": "R3",
            "staff_id": "P4",
            "window": 1
          },
          {
            "task_id": "M1",
            "staff_id": "P3",
            "window": 1
          },
          {
            "task_id": "M2",
            "staff_id": "P2",
            "window": 1
          }
        ],
        "notes": [
          {
            "task_id": "C1",
            "staff_id": null,
            "code": "budget_exceeded",
            "text": "Бюджет вичерпано."
          },
          {
            "task_id": "C2",
            "staff_id": null,
            "code": "budget_exceeded",
            "text": "Бюджет вичерпано."
          },
          {
            "task_id": "C3",
            "staff_id": null,
            "code": "budget_exceeded",
            "text": "Бюджет вичерпано."
          },
          {
            "task_id": "C4",
            "staff_id": null,
            "code": "budget_exceeded",
            "text": "Бюджет вичерпано."
          }
        ],
        "metrics": {
          "spent": 14,
          "hours": {
            "P1": {
              "1": 8
            },
            "P2": {
              "1": 8
            },
            "P3": {
              "1": 2
            },
            "P4": {
              "1": 4
            },
            "P5": {
              "1": 0
            }
          },
          "completed": {
            "teaching": 0,
            "research": 3,
            "mentoring": 2
          },
          "priority_total": 9,
          "priority_assigned": 5,
          "priority_ontime": 5,
          "late": [],
          "deferred": [
            "C1",
            "C2",
            "C3",
            "C4"
          ],
          "qualified_count": 5,
          "overloaded_count": 0,
          "spread_pp": 100,
          "groups": {},
          "grant_ready": null
        }
      }
    ],
    "negotiation": {
      "status": "explain_only",
      "summary": "",
      "accepted_count": 0,
      "base_plan_id": null
    },
    "recommendations": [],
    "result": null,
    "my_role": "education",
    "active_roles": []
  },
  "grant-01": {
    "run_id": "DEMO-GRANT-01",
    "revision": 0,
    "status": "open",
    "rules_version": 2,
    "scenario": {
      "id": "grant-01",
      "title": "Міжнародний грант і екзаменаційна сесія",
      "event": "До кінця першого вікна слід підготувати три частини грантової заявки та паралельно підготувати матеріали для екзаменів.",
      "budget": 12,
      "windows": [
        1,
        2
      ],
      "staff": [
        {
          "id": "P1",
          "name": "Наукова методологія та проєктування курсів",
          "capacity": {
            "1": 4,
            "2": 4
          }
        },
        {
          "id": "P2",
          "name": "Моделювання та планування",
          "capacity": {
            "1": 4,
            "2": 4
          }
        },
        {
          "id": "P3",
          "name": "Практикуми й опрацювання даних",
          "capacity": {
            "1": 3,
            "2": 3
          }
        },
        {
          "id": "P4",
          "name": "Оцінювання та робота з даними",
          "capacity": {
            "1": 3,
            "2": 3
          }
        },
        {
          "id": "P5",
          "name": "Аналітика й оформлення матеріалів",
          "capacity": {
            "1": 2,
            "2": 2
          }
        }
      ],
      "tasks": [
        {
          "id": "E1",
          "title": "Підготувати екзаменаційні завдання",
          "area": "teaching",
          "hours": 4,
          "cost": 2,
          "eligible": [
            "P1",
            "P2"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "E2",
          "title": "Перевірити практичну частину іспиту",
          "area": "teaching",
          "hours": 3,
          "cost": 2,
          "eligible": [
            "P3",
            "P4"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "E3",
          "title": "Підготувати відомості й розклад консультацій",
          "area": "teaching",
          "hours": 2,
          "cost": 1,
          "eligible": [
            "P5",
            "P3"
          ],
          "due": 2,
          "priority": true
        },
        {
          "id": "G1",
          "title": "Підготувати методологію заявки",
          "area": "research",
          "hours": 4,
          "cost": 3,
          "eligible": [
            "P1"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "G2",
          "title": "Скласти план опрацювання даних",
          "area": "research",
          "hours": 3,
          "cost": 2,
          "eligible": [
            "P4",
            "P3"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "G3",
          "title": "Звести кошторис і пакет документів",
          "area": "research",
          "hours": 2,
          "cost": 2,
          "eligible": [
            "P5"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "G4",
          "title": "Додати необов’язковий аналіз чутливості",
          "area": "research",
          "hours": 4,
          "cost": 3,
          "eligible": [
            "P2"
          ],
          "due": 2,
          "priority": false
        }
      ]
    },
    "proposals": [
      {
        "plan_id": "A",
        "title": "Спочатку навчання",
        "reason": "Курси → консультації → дослідження",
        "assignments": [
          {
            "task_id": "E1",
            "staff_id": "P1",
            "window": 1
          },
          {
            "task_id": "E2",
            "staff_id": "P3",
            "window": 1
          },
          {
            "task_id": "E3",
            "staff_id": "P5",
            "window": 1
          },
          {
            "task_id": "G1",
            "staff_id": "P1",
            "window": 2
          },
          {
            "task_id": "G2",
            "staff_id": "P4",
            "window": 1
          },
          {
            "task_id": "G3",
            "staff_id": "P5",
            "window": 2
          }
        ],
        "metrics": {
          "spent": 12,
          "hours": {
            "P1": {
              "1": 4,
              "2": 4
            },
            "P2": {
              "1": 0,
              "2": 0
            },
            "P3": {
              "1": 3,
              "2": 0
            },
            "P4": {
              "1": 3,
              "2": 0
            },
            "P5": {
              "1": 2,
              "2": 2
            }
          },
          "completed": {
            "teaching": 3,
            "research": 3,
            "mentoring": 0
          },
          "priority_total": 6,
          "priority_assigned": 6,
          "priority_ontime": 4,
          "late": [
            "G1",
            "G3"
          ],
          "deferred": [
            "G4"
          ],
          "qualified_count": 6,
          "overloaded_count": 0,
          "spread_pp": 100,
          "groups": {
            "E": {
              "total": 3,
              "ontime": 3
            },
            "G": {
              "total": 3,
              "ontime": 1
            }
          },
          "grant_ready": false
        },
        "notes": [
          {
            "task_id": "G1",
            "staff_id": "P1",
            "code": "late",
            "text": "Перші 4 год P1 зайняті E1. Призначено у вікні 2, після строку."
          },
          {
            "task_id": "G3",
            "staff_id": "P5",
            "code": "late",
            "text": "Перші 2 год P5 зайняті E3. Призначено у вікні 2, після строку."
          },
          {
            "task_id": "G4",
            "staff_id": null,
            "code": "insufficient_budget",
            "text": "Залишок бюджету 0; потрібно 3 од."
          }
        ]
      },
      {
        "plan_id": "B",
        "title": "Спочатку наука",
        "reason": "Дослідження → консультації → курси",
        "assignments": [
          {
            "task_id": "G1",
            "staff_id": "P1",
            "window": 1
          },
          {
            "task_id": "G2",
            "staff_id": "P4",
            "window": 1
          },
          {
            "task_id": "G3",
            "staff_id": "P5",
            "window": 1
          },
          {
            "task_id": "G4",
            "staff_id": "P2",
            "window": 1
          },
          {
            "task_id": "E1",
            "staff_id": "P1",
            "window": 2
          }
        ],
        "metrics": {
          "spent": 12,
          "hours": {
            "P1": {
              "1": 4,
              "2": 4
            },
            "P2": {
              "1": 4,
              "2": 0
            },
            "P3": {
              "1": 0,
              "2": 0
            },
            "P4": {
              "1": 3,
              "2": 0
            },
            "P5": {
              "1": 2,
              "2": 0
            }
          },
          "completed": {
            "teaching": 1,
            "research": 4,
            "mentoring": 0
          },
          "priority_total": 6,
          "priority_assigned": 4,
          "priority_ontime": 3,
          "late": [
            "E1"
          ],
          "deferred": [
            "E2",
            "E3"
          ],
          "qualified_count": 5,
          "overloaded_count": 0,
          "spread_pp": 100,
          "groups": {
            "E": {
              "total": 3,
              "ontime": 0
            },
            "G": {
              "total": 3,
              "ontime": 3
            }
          },
          "grant_ready": true
        },
        "notes": [
          {
            "task_id": "E1",
            "staff_id": "P1",
            "code": "late",
            "text": "Перші 4 год P1 зайняті G1, P2 — G4. Призначено у вікні 2."
          },
          {
            "task_id": "E2",
            "staff_id": null,
            "code": "insufficient_budget",
            "text": "Залишок бюджету 0; потрібно 2 од."
          },
          {
            "task_id": "E3",
            "staff_id": null,
            "code": "insufficient_budget",
            "text": "Залишок бюджету 0; потрібно 1 од."
          }
        ]
      }
    ],
    "negotiation": {
      "base_plan_id": null,
      "status": "ready",
      "summary": "",
      "accepted_count": 0
    },
    "recommendations": [],
    "result": null,
    "my_role": "education",
    "active_roles": []
  },
  "course-01": {
    "run_id": "DEMO-COURSE-01",
    "revision": 0,
    "status": "open",
    "rules_version": 2,
    "scenario": {
      "id": "course-01",
      "title": "Нова дисципліна і завершення досліджень",
      "event": "Термінова розробка нової дисципліни одночасно із завершенням планових досліджень. Лише академічне планування на синтетичних даних.",
      "budget": 14,
      "windows": [
        1,
        2
      ],
      "staff": [
        {
          "id": "P1",
          "name": "Наукова методологія та проєктування курсів",
          "capacity": {
            "1": 4,
            "2": 4
          }
        },
        {
          "id": "P2",
          "name": "Моделювання та планування",
          "capacity": {
            "1": 4,
            "2": 4
          }
        },
        {
          "id": "P3",
          "name": "Практикуми й опрацювання даних",
          "capacity": {
            "1": 3,
            "2": 3
          }
        },
        {
          "id": "P4",
          "name": "Оцінювання та робота з даними",
          "capacity": {
            "1": 3,
            "2": 3
          }
        },
        {
          "id": "P5",
          "name": "Аналітика й оформлення матеріалів",
          "capacity": {
            "1": 2,
            "2": 2
          }
        }
      ],
      "tasks": [
        {
          "id": "N1",
          "title": "Узгодити програму та результати навчання",
          "area": "teaching",
          "hours": 4,
          "cost": 2,
          "eligible": [
            "P2",
            "P1"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "N2",
          "title": "Підготувати практикум на синтетичних даних",
          "area": "teaching",
          "hours": 3,
          "cost": 2,
          "eligible": [
            "P3",
            "P4"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "N3",
          "title": "Підготувати рубрику оцінювання",
          "area": "teaching",
          "hours": 2,
          "cost": 2,
          "eligible": [
            "P5",
            "P4"
          ],
          "due": 2,
          "priority": true
        },
        {
          "id": "N4",
          "title": "Додати факультативний семінар",
          "area": "teaching",
          "hours": 3,
          "cost": 2,
          "eligible": [
            "P4"
          ],
          "due": 2,
          "priority": false
        },
        {
          "id": "S1",
          "title": "Завершити серію модельних експериментів",
          "area": "research",
          "hours": 4,
          "cost": 3,
          "eligible": [
            "P2"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "S2",
          "title": "Узагальнити експериментальні дані",
          "area": "research",
          "hours": 3,
          "cost": 2,
          "eligible": [
            "P3"
          ],
          "due": 1,
          "priority": true
        },
        {
          "id": "S3",
          "title": "Завершити методологічний розділ звіту",
          "area": "research",
          "hours": 4,
          "cost": 3,
          "eligible": [
            "P1"
          ],
          "due": 2,
          "priority": true
        }
      ]
    },
    "proposals": [
      {
        "plan_id": "A",
        "title": "Спочатку навчання",
        "reason": "Курси → консультації → дослідження",
        "assignments": [
          {
            "task_id": "N1",
            "staff_id": "P2",
            "window": 1
          },
          {
            "task_id": "N2",
            "staff_id": "P3",
            "window": 1
          },
          {
            "task_id": "N3",
            "staff_id": "P5",
            "window": 1
          },
          {
            "task_id": "N4",
            "staff_id": "P4",
            "window": 1
          },
          {
            "task_id": "S1",
            "staff_id": "P2",
            "window": 2
          },
          {
            "task_id": "S2",
            "staff_id": "P3",
            "window": 2
          }
        ],
        "metrics": {
          "spent": 13,
          "hours": {
            "P1": {
              "1": 0,
              "2": 0
            },
            "P2": {
              "1": 4,
              "2": 4
            },
            "P3": {
              "1": 3,
              "2": 3
            },
            "P4": {
              "1": 3,
              "2": 0
            },
            "P5": {
              "1": 2,
              "2": 0
            }
          },
          "completed": {
            "teaching": 4,
            "research": 2,
            "mentoring": 0
          },
          "priority_total": 6,
          "priority_assigned": 5,
          "priority_ontime": 3,
          "late": [
            "S1",
            "S2"
          ],
          "deferred": [
            "S3"
          ],
          "qualified_count": 6,
          "overloaded_count": 0,
          "spread_pp": 100,
          "groups": {
            "N": {
              "total": 3,
              "ontime": 3
            },
            "S": {
              "total": 3,
              "ontime": 0
            }
          },
          "grant_ready": null
        },
        "notes": [
          {
            "task_id": "S1",
            "staff_id": "P2",
            "code": "late",
            "text": "Перше вікно P2 зайняте N1; виконання у вікні 2."
          },
          {
            "task_id": "S2",
            "staff_id": "P3",
            "code": "late",
            "text": "Перше вікно P3 зайняте N2; виконання у вікні 2."
          },
          {
            "task_id": "S3",
            "staff_id": null,
            "code": "insufficient_budget",
            "text": "Залишок бюджету 1; потрібно 3 од."
          }
        ]
      },
      {
        "plan_id": "B",
        "title": "Спочатку наука",
        "reason": "Дослідження → консультації → курси",
        "assignments": [
          {
            "task_id": "S1",
            "staff_id": "P2",
            "window": 1
          },
          {
            "task_id": "S2",
            "staff_id": "P3",
            "window": 1
          },
          {
            "task_id": "S3",
            "staff_id": "P1",
            "window": 1
          },
          {
            "task_id": "N1",
            "staff_id": "P2",
            "window": 2
          },
          {
            "task_id": "N2",
            "staff_id": "P4",
            "window": 1
          },
          {
            "task_id": "N3",
            "staff_id": "P5",
            "window": 1
          }
        ],
        "metrics": {
          "spent": 14,
          "hours": {
            "P1": {
              "1": 4,
              "2": 0
            },
            "P2": {
              "1": 4,
              "2": 4
            },
            "P3": {
              "1": 3,
              "2": 0
            },
            "P4": {
              "1": 3,
              "2": 0
            },
            "P5": {
              "1": 2,
              "2": 0
            }
          },
          "completed": {
            "teaching": 3,
            "research": 3,
            "mentoring": 0
          },
          "priority_total": 6,
          "priority_assigned": 6,
          "priority_ontime": 5,
          "late": [
            "N1"
          ],
          "deferred": [
            "N4"
          ],
          "qualified_count": 6,
          "overloaded_count": 0,
          "spread_pp": 50,
          "groups": {
            "N": {
              "total": 3,
              "ontime": 2
            },
            "S": {
              "total": 3,
              "ontime": 3
            }
          },
          "grant_ready": null
        },
        "notes": [
          {
            "task_id": "N1",
            "staff_id": "P2",
            "code": "late",
            "text": "Перше вікно P2 зайняте S1, P1 — S3. N1 призначено у вікні 2."
          },
          {
            "task_id": "N4",
            "staff_id": null,
            "code": "insufficient_budget",
            "text": "Залишок бюджету 0; потрібно 2 од."
          }
        ]
      }
    ],
    "negotiation": {
      "base_plan_id": null,
      "status": "ready",
      "summary": "",
      "accepted_count": 0
    },
    "recommendations": [],
    "result": null,
    "my_role": "education",
    "active_roles": []
  }
};
if(typeof module!=="undefined"&&module.exports)module.exports=S3Fixtures;else globalThis.S3Fixtures=S3Fixtures;
