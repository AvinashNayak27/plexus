import type { GraphNode, GraphResponse } from "@/lib/api";

export type ForceGraphNode = {
  id: string;
  name: string;
  nodeType: string;
  description?: string;
};

export type ForceGraphLink = {
  source: string;
  target: string;
  name: string;
};

export function toMindMapGraph(graph: GraphResponse): {
  nodes: ForceGraphNode[];
  links: ForceGraphLink[];
} {
  const entityNodes = graph.nodes.filter((node) => node.type === "Entity");
  const nodesToUse =
    entityNodes.length > 0
      ? entityNodes
      : graph.nodes.filter((node) => node.type !== "DocumentChunk");

  const nodeIds = new Set(nodesToUse.map((node) => node.id));

  const nodes = nodesToUse.map((node) => ({
    id: node.id,
    name: formatNodeLabel(node),
    nodeType: node.type,
    description:
      typeof node.properties?.description === "string"
        ? node.properties.description
        : undefined,
  }));

  const links = graph.edges
    .filter((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target))
    .map((edge) => ({
      source: edge.source,
      target: edge.target,
      name: edge.label,
    }));

  return { nodes, links };
}

function formatNodeLabel(node: GraphNode): string {
  if (node.type === "Entity") {
    return node.label;
  }
  const prefix = node.label.split("_")[0];
  if (prefix && prefix.length < node.label.length) {
    return prefix;
  }
  return node.label.length > 28 ? `${node.label.slice(0, 25)}…` : node.label;
}

const DOCUMENT_NODE_TYPES = new Set([
  "TextDocument",
  "PdfDocument",
  "AudioDocument",
  "ImageDocument",
  "UnstructuredDocument",
]);

function readDocumentId(node: GraphNode | undefined): string | undefined {
  if (!node) {
    return undefined;
  }

  if (DOCUMENT_NODE_TYPES.has(node.type)) {
    return node.id;
  }

  const documentId = node.properties?.document_id;
  return typeof documentId === "string" ? documentId : undefined;
}

function neighborIds(nodeId: string, edges: GraphResponse["edges"]): string[] {
  const neighbors: string[] = [];
  for (const edge of edges) {
    if (edge.source === nodeId) {
      neighbors.push(edge.target);
    } else if (edge.target === nodeId) {
      neighbors.push(edge.source);
    }
  }
  return neighbors;
}

export function resolveDataIds(nodeId: string, graph: GraphResponse): string[] {
  const nodeById = new Map(graph.nodes.map((node) => [node.id, node]));
  const dataIds = new Set<string>();

  const addFromNode = (node: GraphNode | undefined) => {
    const documentId = readDocumentId(node);
    if (documentId) {
      dataIds.add(documentId);
    }
  };

  const root = nodeById.get(nodeId);
  addFromNode(root);

  for (const neighborId of neighborIds(nodeId, graph.edges)) {
    const neighbor = nodeById.get(neighborId);
    addFromNode(neighbor);

    const chunkId = neighbor?.properties?.source_chunk_id;
    if (typeof chunkId === "string") {
      addFromNode(nodeById.get(chunkId));
    }
  }

  return [...dataIds];
}

function belongsToOtherMemory(node: GraphNode, dataId: string): boolean {
  if (DOCUMENT_NODE_TYPES.has(node.type) && node.id !== dataId) {
    return true;
  }

  const documentId = node.properties?.document_id;
  return typeof documentId === "string" && documentId !== dataId;
}

const EXTRACTED_NEIGHBOR_TYPES = new Set(["Entity", "EntityType"]);

function collectAnchorNodeIds(dataId: string, graph: GraphResponse): Set<string> {
  const nodeById = new Map(graph.nodes.map((node) => [node.id, node]));
  const anchorIds = new Set<string>();

  for (const node of graph.nodes) {
    if (node.id === dataId || node.properties?.document_id === dataId) {
      anchorIds.add(node.id);
    }

    const chunkId = node.properties?.source_chunk_id;
    if (typeof chunkId === "string") {
      const chunk = nodeById.get(chunkId);
      if (chunk?.properties?.document_id === dataId) {
        anchorIds.add(node.id);
      }
    }
  }

  return anchorIds;
}

export function getNodeIdsForDataId(dataId: string, graph: GraphResponse): Set<string> {
  const nodeById = new Map(graph.nodes.map((node) => [node.id, node]));
  const anchorIds = collectAnchorNodeIds(dataId, graph);
  const nodeIds = new Set(anchorIds);

  // Iterate the frozen anchor set only. Iterating `nodeIds` while adding entities
  // would re-walk entity nodes and flood the selection across the whole graph.
  for (const anchorId of anchorIds) {
    for (const neighborId of neighborIds(anchorId, graph.edges)) {
      const neighbor = nodeById.get(neighborId);
      if (!neighbor || belongsToOtherMemory(neighbor, dataId)) {
        continue;
      }

      if (EXTRACTED_NEIGHBOR_TYPES.has(neighbor.type)) {
        nodeIds.add(neighborId);
      }
    }
  }

  return nodeIds;
}

export function getDisplayedNodeIdsForDataId(
  dataId: string,
  graph: GraphResponse,
  displayedNodeIds: Iterable<string>,
): Set<string> {
  const memoryNodeIds = getNodeIdsForDataId(dataId, graph);
  const displayed = new Set(displayedNodeIds);
  const result = new Set<string>();

  for (const nodeId of memoryNodeIds) {
    if (displayed.has(nodeId)) {
      result.add(nodeId);
    }
  }

  return result;
}
