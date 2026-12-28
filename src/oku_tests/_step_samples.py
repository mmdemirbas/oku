"""One diagram of every kind a step can walk, each with the shapes that
have gone wrong: ids with `_` and `-` in them, two arrows between one
pair, an arrow back, a loop, boxes round boxes, an arrow to a box that
holds others. `test_diagram_steps.py` reads them in Python and
`browser/test_diagram_steps.py` asks the drawing the same questions."""

SAMPLES = {
    "flowchart": """flowchart LR
  A[Bir] -->|evet| B(iki)
  A --> B
  B --> A
  B --> B
  subgraph SG [Grup]
    C_1 --> d-2
  end
  B --> SG
  B e1@--> C_1
  A & B ==> E
  E@{ shape: cyl, label: "x" }
  E -. "two words" .-> d-2
  classDef soft fill:#eee
  class A soft""",
    "nested": """flowchart TB
  subgraph outer
    subgraph inner
      k --> l
    end
    m <--> k
  end
  inner --> z{"a (b)"}
  z -- plain --> m""",
    "state": """stateDiagram-v2
  direction LR
  [*] --> Idle
  Idle --> Run : go
  Run --> Idle
  Idle --> Run : again
  Run --> [*]
  state Run {
    [*] --> first
    first --> second
  }
  state "Long name" as waits
  Idle --> waits
  note right of Idle
    a note --> is no arrow
  end note""",
    "class": """classDiagram
  Animal <|-- Duck
  Animal "1" --> "n" Leg : has
  class Box~T~ {
    +put(item) void
  }
  Duck ..> Box~T~
  Duck --> Leg
  Duck --> Leg
  Duck : +swim()""",
    "er": """erDiagram
  CUSTOMER ||--o{ ORDER : places
  ORDER ||--|{ LINE-ITEM : contains
  CUSTOMER ||--o{ ORDER : again
  p[Person] {
    string name
  }
  p }o..o| ORDER : signs""",
    "requirement": """requirementDiagram
  requirement r1 {
    id: 1
    text: holds
    risk: high
    verifymethod: test
  }
  element e1 {
    type: sim
  }
  e1 - satisfies -> r1""",
    "architecture": """architecture-beta
  group api(cloud)[API]
  service db(database)[Database] in api
  service srv(server)[Server] in api
  service disk(disk)[Disk]
  db:L -- R:srv
  srv:B --> T:disk""",
    "block": """block-beta
  columns 3
  a["A"]:2 b
  space
  block:G
    d e(("E"))
  end
  a --> b
  b -- "x" --> d""",
    "c4": """C4Context
  Person(u, "User")
  System_Boundary(sb, "Ours") {
    System(s, "Shop, new")
    SystemDb(t, "Store")
  }
  Rel(u, s, "uses", "https")
  Rel_Back(s, t, "reads")
  BiRel(u, t, "asks")""",
    "git": """gitGraph
  commit id: "a"
  commit id: "a b"
  branch dev
  commit id: "b"
  checkout main
  commit id: "c"
  merge dev id: "m" tag: "v1"
  commit""",
}

SEQUENCE = """sequenceDiagram
  autonumber
  participant A as Ali
  actor B
  A->>B: one
  Note over A,B: a note
  loop daily
  B-->>A: two; A->>A: three
  end
  A->>+C: four<br/>lines
  C--)-A: five
  A-xB: six"""
