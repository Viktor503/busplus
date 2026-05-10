export const API_BASE = "http://127.0.0.1:8000";

export const sampleRoutes = [
  {
    id: 1,
    name: "5A",
    from: "Központ",
    to: "Városliget",
    directions: ["Központ → Városliget", "Városliget → Központ"],
    stops: ["Központ", "Főút", "Állomás", "Városliget"],
  },
  {
    id: 2,
    name: "12",
    from: "Töltés",
    to: "Déli pu.",
    directions: ["Töltés → Déli pu.", "Déli pu. → Töltés"],
    stops: ["Töltés", "Piac", "Déli pu."],
  },
  {
    id: 3,
    name: "7F",
    from: "Rózsák tere",
    to: "Repülőtér",
    directions: ["Rózsák → Repülőtér", "Repülőtér → Rózsák"],
    stops: ["Rózsák tere", "Kinizsi", "Repülőtér"],
  },
];
