import { NODES, type NodeId } from "@/data/starshield";

export function getNode(id: NodeId) {
  const node = NODES.find((candidate) => candidate.id === id);

  if (!node) {
    throw new Error(`Unknown StarShield node: ${id}`);
  }

  return node;
}
