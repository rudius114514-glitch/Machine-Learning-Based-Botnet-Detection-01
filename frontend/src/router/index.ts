import { createRouter, createWebHistory, RouteRecordRaw } from "vue-router";

const AppShell = () => import("../components/AppShell.vue");
const DashboardView = () => import("../views/DashboardView.vue");
const DetectView = () => import("../views/DetectView.vue");
const EvaluationView = () => import("../views/EvaluationView.vue");
const ResultsView = () => import("../views/ResultsView.vue");
const ThreatAnalysisView = () => import("../views/ThreatAnalysisView.vue");

const routes: RouteRecordRaw[] = [
  {
    path: "/",
    component: AppShell,
    redirect: "/dashboard",
    children: [
      { path: "/dashboard", component: DashboardView },
      { path: "/detect", component: DetectView },
      { path: "/evaluation", component: EvaluationView },
      { path: "/analysis", component: ThreatAnalysisView },
      { path: "/threat-analysis", redirect: "/analysis" },
      { path: "/results", component: ResultsView },
      { path: "/compare", redirect: "/detect" },
      { path: "/features", redirect: "/detect" },
      { path: "/about", redirect: "/dashboard" },
    ],
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

export default router;
