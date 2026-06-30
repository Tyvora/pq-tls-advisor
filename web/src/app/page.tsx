"use client";

import dynamic from "next/dynamic";
import { StarShieldLoading } from "@/components/roadmap/StarShieldLoading";

// Render StarShield client-side only (uses framer-motion + viewport units)
const StarShieldExperience = dynamic(
  () => import("@/components/roadmap"),
  {
    ssr: false,
    loading: StarShieldLoading,
  }
);

export default function Home() {
  return <StarShieldExperience />;
}
