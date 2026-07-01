"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  BrainCircuit,
  Compass,
  Database,
  FileText,
  FlaskConical,
  Search,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import { NODES, type ConstellationNode, type NodeId } from "@/data/starshield";
import { getNode } from "@/utils/starshield";
import { PANELS } from "./panels";

type RoadmapId = NodeId | "next" | "ai";
type LabelSide = "right" | "top";

interface RoadmapStage {
  id: RoadmapId;
  index: number;
  titleAr: string;
  titleEn: string;
  x: number;
  y: number;
  labelSide: LabelSide;
  Icon: LucideIcon;
  isPlaceholder?: boolean;
  route?: string;
}

const ROADMAP_LAYOUT: Record<
  NodeId,
  Pick<RoadmapStage, "x" | "y" | "labelSide" | "Icon">
> = {
  core: { x: 11, y: 31, labelSide: "right", Icon: Search },
  tls: { x: 13, y: 50, labelSide: "right", Icon: FileText },
  lab: { x: 32, y: 63, labelSide: "right", Icon: FlaskConical },
  results: { x: 47, y: 84, labelSide: "top", Icon: BarChart3 },
  kb: { x: 64, y: 72, labelSide: "right", Icon: Database },
  advisor: { x: 70, y: 50, labelSide: "right", Icon: Compass },
};

const NEXT_STAGE: RoadmapStage = {
  id: "next",
  index: 7,
  titleAr: "التجربة الحية",
  titleEn: "Live Advisor Demo",
  x: 82,
  y: 31,
  labelSide: "right",
  Icon: Sparkles,
  route: "/advisor",
};

const AI_STAGE: RoadmapStage = {
  id: "ai",
  index: 8,
  titleAr: "طبقة الذكاء الاصطناعي",
  titleEn: "AI Decision Layer",
  x: 89,
  y: 15,
  labelSide: "top",
  Icon: BrainCircuit,
  route: "/ai",
};

const ROADMAP_PATH =
  "M 10 32 C 1 36, 5 49, 13 50 C 21 51, 25 57, 32 63 C 38 68, 36 82, 47 84 C 56 86, 62 78, 64 72 C 70 59, 66 52, 70 50 C 73 38, 76 32, 82 31 C 88 30, 90 22, 89 15";
const ADVISOR_URL = "http://127.0.0.1:8000/";

export default function StarShieldExperience() {
  const router = useRouter();
  const [active, setActive] = useState<NodeId | null>(null);
  const [hovered, setHovered] = useState<RoadmapId | null>(null);
  const [isAdvisorOpen, setIsAdvisorOpen] = useState(false);

  const stages = useMemo<RoadmapStage[]>(() => {
    const currentStages = NODES.map((node) => ({
      id: node.id,
      index: node.index,
      titleAr: node.titleAr,
      titleEn: node.titleEn,
      ...ROADMAP_LAYOUT[node.id],
    }));

    return [...currentStages, NEXT_STAGE, AI_STAGE];
  }, []);

  const activeStage = active
    ? stages.find((stage) => stage.id === active) ?? null
    : null;
  const ActivePanel = active ? PANELS[active] : null;

  useEffect(() => {
    if (!isAdvisorOpen) return;

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, [isAdvisorOpen]);

  return (
    <div
      className="roadmap-background relative h-screen w-screen overflow-hidden bg-background text-foreground"
      dir="rtl"
    >
      <motion.div
        className="absolute left-1/2 top-1/2 z-10 aspect-[16/9] -translate-x-1/2 -translate-y-1/2"
        style={{ width: "min(100vw, 177.7778vh)" }}
        animate={{
          opacity: active || isAdvisorOpen ? 0.34 : 1,
          scale: active || isAdvisorOpen ? 0.985 : 1,
          filter: active || isAdvisorOpen ? "blur(1.5px)" : "blur(0px)",
        }}
        transition={{ duration: 0.45, ease: [0.4, 0, 0.2, 1] }}
      >
        <RoadmapHeader />
        <RoadmapPath stages={stages} hovered={hovered} />

        {stages.map((stage) => (
          <RoadmapNode
            key={stage.id}
            stage={stage}
            isHovered={hovered === stage.id}
            isDimmed={hovered !== null && hovered !== stage.id}
            isPortalActive={stage.id === "next" && isAdvisorOpen}
            onHover={(isHovering) => setHovered(isHovering ? stage.id : null)}
            onClick={() => {
              if (stage.route) {
                router.push(stage.route);
                return;
              }
              // Route stages ("next"/"ai") returned above; the rest are real NodeIds.
              setActive(stage.id as NodeId);
            }}
          />
        ))}
      </motion.div>

      <AnimatePresence>
        {isAdvisorOpen && (
          <AdvisorOverlay
            key="advisor-overlay"
            onBack={() => setIsAdvisorOpen(false)}
          />
        )}
        {active && ActivePanel && activeStage && (
          <PanelView
            key="panel"
            node={getNode(active)}
            origin={activeStage}
            onBack={() => setActive(null)}
            onNavigate={(id) => setActive(id)}
          >
            <ActivePanel />
          </PanelView>
        )}
      </AnimatePresence>
    </div>
  );
}

function RoadmapHeader() {
  return (
    <motion.header
      className="absolute left-1/2 top-[5.2%] z-20 flex -translate-x-1/2 items-center gap-4 md:gap-6"
      dir="ltr"
      initial={{ opacity: 0, y: -12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
    >
      <StarShieldMark />
      <div className="h-14 w-px bg-primary/65 md:h-20" />
      <div className="font-serif text-4xl leading-none text-primary md:text-7xl">
        StarShield
      </div>
    </motion.header>
  );
}

function StarShieldMark() {
  return (
    <div className="relative flex h-16 w-16 items-center justify-center overflow-hidden rounded-full border border-primary/30 bg-card shadow-[0_8px_22px_rgba(33,37,47,0.18)] md:h-24 md:w-24">
      <img
        src="/starshield-logo.png"
        alt="StarShield"
        className="h-full w-full scale-[1.08] rounded-full object-cover"
      />
    </div>
  );
}

function RoadmapPath({
  stages,
  hovered,
}: {
  stages: RoadmapStage[];
  hovered: RoadmapId | null;
}) {
  return (
    <svg
      className="pointer-events-none absolute inset-0 h-full w-full"
      viewBox="0 0 100 100"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <path
        d={ROADMAP_PATH}
        fill="none"
        stroke="#9D9F97"
        strokeOpacity="0.2"
        strokeWidth="1.45"
        vectorEffect="non-scaling-stroke"
      />
      <motion.path
        d={ROADMAP_PATH}
        fill="none"
        stroke="#415365"
        strokeWidth="0.72"
        strokeLinecap="round"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
        initial={{ pathLength: 0, opacity: 0 }}
        animate={{ pathLength: 1, opacity: hovered ? 0.78 : 0.94 }}
        transition={{ duration: 1.35, ease: [0.65, 0, 0.35, 1] }}
      />
      <motion.path
        d={ROADMAP_PATH}
        fill="none"
        stroke="#697F93"
        strokeWidth="0.28"
        strokeDasharray="1.5 5"
        strokeLinecap="round"
        vectorEffect="non-scaling-stroke"
        initial={{ pathLength: 0, opacity: 0 }}
        animate={{ pathLength: 1, opacity: 0.75 }}
        transition={{ duration: 1.15, delay: 0.25, ease: "easeOut" }}
      />
      {stages.map((stage) => (
        <motion.circle
          key={stage.id}
          cx={stage.x}
          cy={stage.y}
          r="0.72"
          fill="#415365"
          initial={{ opacity: 0, scale: 0 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.45 + stage.index * 0.08, duration: 0.32 }}
        />
      ))}
    </svg>
  );
}

function RoadmapNode({
  stage,
  isHovered,
  isDimmed,
  isPortalActive,
  onHover,
  onClick,
}: {
  stage: RoadmapStage;
  isHovered: boolean;
  isDimmed: boolean;
  isPortalActive: boolean;
  onHover: (isHovering: boolean) => void;
  onClick: () => void;
}) {
  const Icon = stage.Icon;
  const labelClass =
    stage.labelSide === "top"
      ? "bottom-[calc(100%+0.95rem)] left-1/2 -translate-x-1/2 text-center"
      : "left-[calc(100%+1.35rem)] top-1/2 -translate-y-1/2 text-right";

  return (
    <motion.button
      type="button"
      aria-label={`${stage.titleAr} - ${stage.titleEn}`}
      aria-disabled={stage.isPlaceholder}
      onClick={onClick}
      onMouseEnter={() => onHover(true)}
      onMouseLeave={() => onHover(false)}
      className={`absolute z-20 flex h-14 w-14 items-center justify-center rounded-full outline-none sm:h-16 sm:w-16 md:h-24 md:w-24 ${
        stage.isPlaceholder ? "cursor-default" : "cursor-pointer"
      }`}
      style={{
        left: `${stage.x}%`,
        top: `${stage.y}%`,
      }}
      initial={{ opacity: 0, scale: 0.78, x: "-50%", y: "-50%" }}
      animate={{
        opacity: isDimmed ? 0.46 : 1,
        scale: isPortalActive ? 1.1 : isHovered ? 1.055 : 1,
        x: "-50%",
        y: "-50%",
      }}
      transition={{
        opacity: { duration: 0.35, delay: 0.12 + stage.index * 0.09 },
        scale: { duration: 0.22 },
      }}
    >
      <span
        className={`absolute inset-0 rounded-full border shadow-[0_12px_26px_rgba(33,37,47,0.22)] transition-all duration-300 ${
          isHovered || isPortalActive
            ? "border-primary bg-card shadow-[0_18px_34px_rgba(65,83,101,0.28)]"
            : "border-accent/75 bg-card"
        }`}
      />
      <span className="absolute inset-1.5 rounded-full border border-secondary bg-[#f8f6ef] md:inset-2" />
      <span className="relative flex h-8 w-8 items-center justify-center rounded-full text-primary sm:h-10 sm:w-10 md:h-14 md:w-14">
        <Icon strokeWidth={1.8} className="h-6 w-6 sm:h-7 sm:w-7 md:h-9 md:w-9" />
      </span>

      <span
        className={`pointer-events-none absolute w-36 sm:w-44 md:w-56 ${labelClass} ${
          stage.isPlaceholder ? "opacity-90" : ""
        }`}
      >
        <span className="block text-xs font-bold leading-tight text-primary sm:text-sm md:text-xl lg:text-2xl">
          {stage.titleAr}
        </span>
        <span className="mt-1 block font-mono text-[10px] text-foreground sm:text-xs md:text-base">
          {stage.titleEn}
        </span>
      </span>
    </motion.button>
  );
}

function AdvisorOverlay({ onBack }: { onBack: () => void }) {
  return (
    <motion.div
      className="fixed inset-0 z-50 bg-background/85 p-0 backdrop-blur-sm"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
      dir="rtl"
    >
      <motion.div
        className="flex h-full w-full flex-col overflow-hidden bg-[#fbfaf6]"
        initial={{ opacity: 0, scale: 0.92, y: 28 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.965, y: 16 }}
        transition={{ duration: 0.62, ease: [0.22, 1, 0.36, 1] }}
      >
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-primary/15 bg-[#fbfaf6]/95 px-4 py-3 shadow-sm backdrop-blur-md md:px-6">
          <button
            type="button"
            onClick={onBack}
            className="group flex items-center gap-2 rounded-full border border-primary/20 bg-card px-4 py-2 text-xs font-semibold text-primary shadow-sm transition-all hover:border-primary/45 hover:bg-background md:text-sm"
          >
            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            <span>العودة إلى خريطة المشروع</span>
          </button>

          <div className="hidden items-center gap-2 md:flex">
            <span className="inline-block h-2 w-2 rounded-full bg-primary" />
            <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
              StarShield | Live Advisor Demo
            </span>
          </div>
        </div>

        <div className="min-h-0 flex-1 overflow-hidden">
          <iframe
            title="StarShield Decision Advisor"
            src={ADVISOR_URL}
            className="h-full w-full border-0 bg-[#fbfaf6]"
          />
        </div>
      </motion.div>
    </motion.div>
  );
}

function PanelView({
  node,
  origin,
  onBack,
  onNavigate,
  children,
}: {
  node: ConstellationNode;
  origin: RoadmapStage;
  onBack: () => void;
  onNavigate: (id: NodeId) => void;
  children: ReactNode;
}) {
  return (
    <motion.div
      className="absolute inset-0 z-40 flex items-center justify-center bg-background/65 px-4 py-4 backdrop-blur-[2px] md:px-10 md:py-8"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.28 }}
      dir="rtl"
    >
      <motion.div
        className="flex h-full max-h-[920px] w-full max-w-6xl flex-col overflow-hidden rounded-[28px] border border-primary/15 bg-card/95 shadow-[0_28px_80px_rgba(33,37,47,0.28)]"
        initial={{
          opacity: 0,
          scale: 0.86,
          x: `${(origin.x - 50) * 0.45}%`,
          y: `${(origin.y - 50) * 0.45}%`,
        }}
        animate={{ opacity: 1, scale: 1, x: 0, y: 0 }}
        exit={{
          opacity: 0,
          scale: 0.92,
          transition: { duration: 0.22 },
        }}
        transition={{
          duration: 0.55,
          ease: [0.32, 0.72, 0, 1],
        }}
      >
        <div className="flex items-center justify-between border-b border-primary/15 bg-background/55 px-4 py-3 md:px-6">
          <button
            type="button"
            onClick={onBack}
            className="group flex items-center gap-2 rounded-full border border-primary/20 bg-card px-3 py-1.5 text-xs font-semibold text-primary shadow-sm transition-all hover:border-primary/45 hover:bg-background"
          >
            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            <span>العودة إلى الخريطة</span>
          </button>

          <div className="flex items-center gap-2">
            <span className="inline-block h-2 w-2 rounded-full bg-primary" />
            <span className="font-mono text-[10px] uppercase text-muted-foreground">
              StarShield | {node.titleEn}
            </span>
          </div>

          <div className="hidden items-center gap-1 md:flex">
            {NODES.map((item) => {
              const isActive = item.id === node.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onNavigate(item.id)}
                  className={`flex h-8 w-8 items-center justify-center rounded-full border font-mono text-[10px] transition-all ${
                    isActive
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-primary/20 bg-background text-primary hover:border-primary/45"
                  }`}
                  aria-label={item.titleAr}
                  title={item.titleAr}
                >
                  {item.icon}
                </button>
              );
            })}
          </div>
        </div>

        <div className="panel-scroll relative flex-1 overflow-y-auto">
          <div className="mx-auto max-w-5xl px-5 py-6 md:px-8 md:py-8">
            {children}

            <div className="mt-10 flex items-center justify-between border-t border-primary/15 pt-4">
              <div className="font-mono text-[10px] uppercase text-muted-foreground">
                StarShield | Evidence-based PQ-TLS Advisor
              </div>
              <div className="flex items-center gap-1.5 md:hidden">
                {NODES.map((item) => {
                  const isActive = item.id === node.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => onNavigate(item.id)}
                      className={`flex h-7 w-7 items-center justify-center rounded-full font-mono text-[9px] ${
                        isActive
                          ? "bg-primary text-primary-foreground"
                          : "bg-background text-primary"
                      }`}
                    >
                      {item.icon}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}
