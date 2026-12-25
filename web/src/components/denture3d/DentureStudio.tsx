import React, { Component, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { ContactShadows, Environment, Html, Lightformer, OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import {
  Eye,
  EyeOff,
  RotateCcw,
  Sparkles,
  ShieldCheck,
  Layers,
  ZoomIn,
  ZoomOut,
  Box,
  ArrowUpRight,
  Droplets,
  Brush,
} from 'lucide-react';
import { apiRequest } from '../../lib/api';
import { EducationItem } from '../../types';
import {
  archCurvePoint,
  buildAkerClaspGeometry,
  buildGumBaseGeometry,
  buildOcclusalRestGeometry,
  buildPalateGeometry,
  buildRpdMajorConnectorGeometry,
  buildToothCrownGeometry,
  getArchToothPlacements,
} from './buildDentureGeometry';
import { createDentureTextureMaps } from './textures';

export type DentureModelMode = 'complete' | 'rpd';
export type ArchViewMode = 'closed' | 'open' | 'upper' | 'lower';
export type ComponentKey = 'tooth' | 'gum_base' | 'clasp' | 'major_connector';

const COMPONENT_META: Record<
  ComponentKey,
  {
    label: string;
    shortLabel: string;
    fallbackTitle: string;
    fallbackSummary: string;
    fallbackBody: string;
    tipBrush: string;
    tipSoak: string;
  }
> = {
  tooth: {
    label: 'Artificial Teeth',
    shortLabel: 'Teeth',
    fallbackTitle: 'Artificial Teeth — Gentle Daily Brushing',
    fallbackSummary: 'Brush once daily with a soft denture brush over a folded towel.',
    fallbackBody:
      'Acrylic teeth are gentler than natural enamel. Avoid gritty whitening toothpastes and hot water; rinse thoroughly after every meal.',
    tipBrush: 'Use a soft-bristle denture brush and non-abrasive cleanser.',
    tipSoak: 'Rinse under cool or lukewarm running water after meals.',
  },
  gum_base: {
    label: 'Acrylic Gum Base',
    shortLabel: 'Gum Base',
    fallbackTitle: 'Acrylic Gum Base — Tissue Fit & Overnight Soaking',
    fallbackSummary: 'Remove nightly and submerge in cool clean water so gums rest.',
    fallbackBody:
      'The gum-coloured PMMA base conforms to your alveolar ridge and palate. Never boil dentures, as heat can permanently distort the fit.',
    tipBrush: 'Clean inner ridge gently to remove adhesive or plaque film.',
    tipSoak: 'Submerge completely overnight in clean cool water or cleanser.',
  },
  clasp: {
    label: 'RPD Metallic Clasps',
    shortLabel: 'RPD Clasp',
    fallbackTitle: 'RPD Metallic Clasps — Protecting Anchor Teeth',
    fallbackSummary: 'Clean inside curved clasp arms softly and remove with both hands.',
    fallbackBody:
      'Cobalt-chromium clasps embrace abutment teeth for steady retention. Support the metal frame in your palm — never bend clasps or bite into place.',
    tipBrush: 'Sweep gently around inner curved arms with a soft brush.',
    tipSoak: 'Use metal-safe cleansers only; never soak alloy in bleach.',
  },
  major_connector: {
    label: 'Major Connector',
    shortLabel: 'Palatal Strap',
    fallbackTitle: 'Major Connector — Palatal Strap Care',
    fallbackSummary: 'Keep the cast cobalt-chromium framework free of bleach or harsh acids.',
    fallbackBody:
      'This rigid metallic strap connects the left and right partial saddles. Report any looseness, rocking, or mucosal rubbing directly to your dentist.',
    tipBrush: 'Brush both polished and tissue-facing metal surfaces lightly.',
    tipSoak: 'Store safely in a covered soaking case away from hot water.',
  },
};

interface CameraGoal {
  pos: [number, number, number];
  target: [number, number, number];
}

interface ZoomCommand {
  seq: number;
  factor: number; // < 1 zooms in, > 1 zooms out
}

const CameraRig: React.FC<{
  goal: CameraGoal | null;
  zoomCmd: ZoomCommand | null;
  controlsRef: React.RefObject<any>;
}> = ({ goal, zoomCmd, controlsRef }) => {
  const { camera } = useThree();
  const goalPos = useRef<THREE.Vector3 | null>(null);
  const goalTarget = useRef<THREE.Vector3 | null>(null);
  const lastZoomSeq = useRef(0);

  useEffect(() => {
    if (goal) {
      goalPos.current = new THREE.Vector3(...goal.pos);
      goalTarget.current = new THREE.Vector3(...goal.target);
    }
  }, [goal]);

  useEffect(() => {
    if (!zoomCmd || zoomCmd.seq === lastZoomSeq.current || !controlsRef.current) return;
    lastZoomSeq.current = zoomCmd.seq;
    const target = controlsRef.current.target.clone() as THREE.Vector3;
    const offset = camera.position.clone().sub(target);
    const nextDist = THREE.MathUtils.clamp(offset.length() * zoomCmd.factor, 2.55, 8.8);
    offset.setLength(nextDist);
    goalPos.current = target.clone().add(offset);
    goalTarget.current = target;
  }, [zoomCmd, camera, controlsRef]);

  useFrame((_, delta) => {
    if (!goalPos.current || !goalTarget.current || !controlsRef.current) return;
    const step = 1 - Math.exp(-6 * Math.min(delta, 0.05));
    camera.position.lerp(goalPos.current, step);
    controlsRef.current.target.lerp(goalTarget.current, step);
    controlsRef.current.update();
    if (
      camera.position.distanceTo(goalPos.current) < 0.03 &&
      controlsRef.current.target.distanceTo(goalTarget.current) < 0.03
    ) {
      goalPos.current = null;
      goalTarget.current = null;
    }
  });

  return null;
};

const StudioPedestal: React.FC = () => (
  <group position={[0, -1.62, -0.15]}>
    <mesh receiveShadow position={[0, -0.12, 0]}>
      <cylinderGeometry args={[2.38, 2.5, 0.24, 64]} />
      <meshStandardMaterial color="#EFEAE0" roughness={0.62} metalness={0.04} />
    </mesh>
    <mesh receiveShadow position={[0, 0.015, 0]}>
      <cylinderGeometry args={[2.22, 2.34, 0.04, 64]} />
      <meshStandardMaterial color="#FAF8F3" roughness={0.42} metalness={0.02} />
    </mesh>
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.036, 0]}>
      <ringGeometry args={[2.13, 2.18, 72]} />
      <meshBasicMaterial color="#D8D1C4" transparent opacity={0.85} />
    </mesh>
  </group>
);

const DentureAssembly: React.FC<{
  mode: DentureModelMode;
  archView: ArchViewMode;
  selected: ComponentKey | null;
  onSelect: (k: ComponentKey) => void;
  showHotspots: boolean;
}> = ({ mode, archView, selected, onSelect, showHotspots }) => {
  const maps = useMemo(() => createDentureTextureMaps(), []);
  useEffect(() => () => maps.dispose(), [maps]);

  const upperTeeth = useMemo(() => getArchToothPlacements(true), []);
  const lowerTeeth = useMemo(() => getArchToothPlacements(false), []);

  const upperGumFull = useMemo(() => buildGumBaseGeometry(true, -0.99, 0.99, 80, 0.56, true), []);
  const lowerGumFull = useMemo(() => buildGumBaseGeometry(false, -0.99, 0.99, 80, 0.50, true), []);
  const palateGeom = useMemo(() => buildPalateGeometry(), []);
  const connectorGeom = useMemo(() => buildRpdMajorConnectorGeometry(), []);

  const rpdSaddleLeft = useMemo(() => buildGumBaseGeometry(true, -0.68, -0.40, 24, 0.44, true), []);
  const rpdSaddleRight = useMemo(() => buildGumBaseGeometry(true, 0.40, 0.68, 24, 0.44, true), []);

  const toothGeoms = useMemo(() => {
    const cache: Record<string, THREE.BufferGeometry> = {};
    for (const t of [...upperTeeth, ...lowerTeeth]) {
      const k = `${t.kind}-${t.width.toFixed(2)}-${t.depth.toFixed(2)}-${t.height.toFixed(2)}`;
      if (!cache[k]) cache[k] = buildToothCrownGeometry(t.kind, t.width, t.depth, t.height);
    }
    return cache;
  }, [upperTeeth, lowerTeeth]);

  const clasps = useMemo(() => {
    const anchors = upperTeeth.filter((t) => t.isAbutment);
    return anchors.map((tooth) => ({
      key: `clasp-${tooth.index}`,
      clasp: buildAkerClaspGeometry(tooth),
      rest: buildOcclusalRestGeometry(tooth),
    }));
  }, [upperTeeth]);

  const toothSpot = useMemo(() => archCurvePoint(0.08, true), []);
  const gumSpot = useMemo(() => archCurvePoint(-0.56, true), []);
  const claspAnchor = useMemo(
    () => upperTeeth.find((t) => t.side === 1 && t.kind === 'molar' && t.isAbutment),
    [upperTeeth],
  );

  useEffect(() => {
    return () => {
      upperGumFull.dispose();
      lowerGumFull.dispose();
      palateGeom.dispose();
      connectorGeom.dispose();
      rpdSaddleLeft.dispose();
      rpdSaddleRight.dispose();
      Object.values(toothGeoms).forEach((g) => g.dispose());
      clasps.forEach((c) => {
        c.clasp.dispose();
        c.rest.dispose();
      });
    };
  }, [upperGumFull, lowerGumFull, palateGeom, connectorGeom, rpdSaddleLeft, rpdSaddleRight, toothGeoms, clasps]);

  const upperGroupRef = useRef<THREE.Group>(null);
  const lowerGroupRef = useRef<THREE.Group>(null);
  const rootRef = useRef<THREE.Group>(null);

  useFrame((state, delta) => {
    const dt = Math.min(delta, 0.05);
    const k = 1 - Math.exp(-6 * dt);
    const targetUpperY = archView === 'open' ? 0.72 : archView === 'upper' ? 0.16 : 0.36;
    const targetLowerY = archView === 'open' ? -0.70 : archView === 'lower' ? -0.18 : -0.34;
    const targetLowerRot = archView === 'open' ? 0.14 : 0;

    if (upperGroupRef.current) {
      upperGroupRef.current.position.y = THREE.MathUtils.lerp(upperGroupRef.current.position.y, targetUpperY, k);
    }
    if (lowerGroupRef.current) {
      lowerGroupRef.current.position.y = THREE.MathUtils.lerp(lowerGroupRef.current.position.y, targetLowerY, k);
      lowerGroupRef.current.rotation.x = THREE.MathUtils.lerp(lowerGroupRef.current.rotation.x, targetLowerRot, k);
    }
    if (rootRef.current) {
      rootRef.current.position.y = Math.sin(state.clock.elapsedTime * 0.7) * 0.025;
    }
  });

  const gumEmissive = selected === 'gum_base' ? '#3D8B78' : '#000000';
  const toothEmissive = selected === 'tooth' ? '#155E63' : '#000000';
  const claspEmissive = selected === 'clasp' ? '#3D8B78' : '#000000';
  const connEmissive = selected === 'major_connector' ? '#3D8B78' : '#000000';

  const handleStopSelect = (key: ComponentKey) => (e: any) => {
    e.stopPropagation();
    onSelect(key);
  };

  const showUpper = archView !== 'lower';
  const showLower = archView !== 'upper' && mode === 'complete';

  const hotspotPill = (key: ComponentKey, label: string, pos: [number, number, number]) => {
    const isActive = selected === key;
    return (
      <Html key={key} position={pos} center zIndexRange={[10, 0]} style={{ pointerEvents: 'auto' }}>
        <button
          type="button"
          onClick={() => onSelect(key)}
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold shadow-card border whitespace-nowrap transition-all ${
            isActive
              ? 'bg-deep-teal text-white border-deep-teal'
              : 'bg-white/95 text-charcoal border-warm-border hover:border-deep-teal'
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full shrink-0 ${isActive ? 'bg-[#8AD4BF]' : 'bg-deep-teal'}`}
            aria-hidden="true"
          />
          {label}
        </button>
      </Html>
    );
  };

  return (
    <group ref={rootRef}>
      {showUpper && (
        <group ref={upperGroupRef} position={[0, 0.36, 0]}>
          {mode === 'complete' ? (
            <>
              <mesh
                geometry={upperGumFull}
                castShadow
                receiveShadow
                onClick={handleStopSelect('gum_base')}
                onPointerOver={() => (document.body.style.cursor = 'pointer')}
                onPointerOut={() => (document.body.style.cursor = 'auto')}
              >
                <meshPhysicalMaterial
                  map={maps.gumColor}
                  bumpMap={maps.gumBump}
                  bumpScale={0.018}
                  roughness={0.33}
                  clearcoat={0.46}
                  clearcoatRoughness={0.26}
                  emissive={gumEmissive}
                  emissiveIntensity={selected === 'gum_base' ? 0.22 : 0}
                  side={THREE.DoubleSide}
                />
              </mesh>
              <mesh geometry={palateGeom} castShadow receiveShadow onClick={handleStopSelect('gum_base')}>
                <meshPhysicalMaterial
                  map={maps.gumColor}
                  bumpMap={maps.gumBump}
                  bumpScale={0.024}
                  roughness={0.36}
                  clearcoat={0.38}
                  emissive={gumEmissive}
                  emissiveIntensity={selected === 'gum_base' ? 0.18 : 0}
                  side={THREE.DoubleSide}
                />
              </mesh>
            </>
          ) : (
            <>
              {[rpdSaddleLeft, rpdSaddleRight].map((g, i) => (
                <mesh
                  key={i}
                  geometry={g}
                  castShadow
                  receiveShadow
                  onClick={handleStopSelect('gum_base')}
                  onPointerOver={() => (document.body.style.cursor = 'pointer')}
                  onPointerOut={() => (document.body.style.cursor = 'auto')}
                >
                  <meshPhysicalMaterial
                    map={maps.gumColor}
                    bumpMap={maps.gumBump}
                    bumpScale={0.016}
                    roughness={0.31}
                    clearcoat={0.48}
                    emissive={gumEmissive}
                    emissiveIntensity={selected === 'gum_base' ? 0.22 : 0}
                    side={THREE.DoubleSide}
                  />
                </mesh>
              ))}

              <mesh
                geometry={connectorGeom}
                castShadow
                receiveShadow
                onClick={handleStopSelect('major_connector')}
                onPointerOver={() => (document.body.style.cursor = 'pointer')}
                onPointerOut={() => (document.body.style.cursor = 'auto')}
              >
                <meshStandardMaterial
                  color="#B8C2C8"
                  bumpMap={maps.metalBump}
                  bumpScale={0.008}
                  metalness={0.93}
                  roughness={0.18}
                  emissive={connEmissive}
                  emissiveIntensity={selected === 'major_connector' ? 0.28 : 0}
                  side={THREE.DoubleSide}
                />
              </mesh>

              {clasps.map((c) => (
                <group
                  key={c.key}
                  onClick={handleStopSelect('clasp')}
                  onPointerOver={() => (document.body.style.cursor = 'pointer')}
                  onPointerOut={() => (document.body.style.cursor = 'auto')}
                >
                  <mesh geometry={c.clasp} castShadow>
                    <meshStandardMaterial
                      color="#CAD4DA"
                      metalness={0.96}
                      roughness={0.14}
                      emissive={claspEmissive}
                      emissiveIntensity={selected === 'clasp' ? 0.35 : 0}
                    />
                  </mesh>
                  <mesh geometry={c.rest} castShadow>
                    <meshStandardMaterial
                      color="#CAD4DA"
                      metalness={0.96}
                      roughness={0.16}
                      emissive={claspEmissive}
                      emissiveIntensity={selected === 'clasp' ? 0.35 : 0}
                    />
                  </mesh>
                </group>
              ))}
            </>
          )}

          {upperTeeth.map((t) => {
            const k = `${t.kind}-${t.width.toFixed(2)}-${t.depth.toFixed(2)}-${t.height.toFixed(2)}`;
            const isNaturalAnchor = mode === 'rpd' && !t.isRpdProsthetic;
            return (
              <group key={`u-${t.index}`} position={[t.position.x, t.position.y + 0.01, t.position.z]} rotation={[0, t.yaw, 0]}>
                <mesh
                  geometry={toothGeoms[k]}
                  rotation={[0, 0, Math.PI]}
                  castShadow
                  receiveShadow
                  onClick={handleStopSelect('tooth')}
                  onPointerOver={() => (document.body.style.cursor = 'pointer')}
                  onPointerOut={() => (document.body.style.cursor = 'auto')}
                >
                  <meshPhysicalMaterial
                    map={maps.toothColor}
                    bumpMap={maps.toothBump}
                    bumpScale={0.004}
                    color={isNaturalAnchor ? '#E7E1D2' : '#FCF9F1'}
                    transparent={isNaturalAnchor}
                    opacity={isNaturalAnchor ? 0.48 : 1}
                    roughness={isNaturalAnchor ? 0.44 : 0.15}
                    clearcoat={isNaturalAnchor ? 0.12 : 0.78}
                    clearcoatRoughness={0.12}
                    emissive={toothEmissive}
                    emissiveIntensity={selected === 'tooth' && !isNaturalAnchor ? 0.2 : 0}
                  />
                </mesh>
              </group>
            );
          })}

          {showHotspots && (
            <>
              {hotspotPill('tooth', 'Teeth', [toothSpot.x, -0.34, toothSpot.z + 0.22])}
              {hotspotPill('gum_base', mode === 'rpd' ? 'Acrylic Saddle' : 'Gum Base', [gumSpot.x - 0.18, 0.36, gumSpot.z])}
              {mode === 'rpd' && claspAnchor && hotspotPill('clasp', 'RPD Clasp', [claspAnchor.position.x + 0.34, -0.05, claspAnchor.position.z])}
              {mode === 'rpd' && hotspotPill('major_connector', 'Palatal Strap', [0, 0.72, -0.06])}
            </>
          )}
        </group>
      )}

      {showLower && (
        <group ref={lowerGroupRef} position={[0, -0.34, -0.02]}>
          <mesh
            geometry={lowerGumFull}
            castShadow
            receiveShadow
            onClick={handleStopSelect('gum_base')}
            onPointerOver={() => (document.body.style.cursor = 'pointer')}
            onPointerOut={() => (document.body.style.cursor = 'auto')}
          >
            <meshPhysicalMaterial
              map={maps.gumColor}
              bumpMap={maps.gumBump}
              bumpScale={0.018}
              roughness={0.33}
              clearcoat={0.44}
              clearcoatRoughness={0.26}
              emissive={gumEmissive}
              emissiveIntensity={selected === 'gum_base' ? 0.22 : 0}
              side={THREE.DoubleSide}
            />
          </mesh>
          {lowerTeeth.map((t) => {
            const k = `${t.kind}-${t.width.toFixed(2)}-${t.depth.toFixed(2)}-${t.height.toFixed(2)}`;
            return (
              <group key={`l-${t.index}`} position={[t.position.x, t.position.y - 0.02, t.position.z]} rotation={[0, t.yaw, 0]}>
                <mesh
                  geometry={toothGeoms[k]}
                  castShadow
                  receiveShadow
                  onClick={handleStopSelect('tooth')}
                  onPointerOver={() => (document.body.style.cursor = 'pointer')}
                  onPointerOut={() => (document.body.style.cursor = 'auto')}
                >
                  <meshPhysicalMaterial
                    map={maps.toothColor}
                    bumpMap={maps.toothBump}
                    bumpScale={0.004}
                    color="#FCF9F1"
                    roughness={0.15}
                    clearcoat={0.78}
                    clearcoatRoughness={0.12}
                    emissive={toothEmissive}
                    emissiveIntensity={selected === 'tooth' ? 0.2 : 0}
                  />
                </mesh>
              </group>
            );
          })}
          {showHotspots && archView === 'lower' && (
            <>
              {hotspotPill('tooth', 'Teeth', [0.22, 0.36, 1.38])}
              {hotspotPill('gum_base', 'Gum Base', [-1.25, -0.25, -0.1])}
            </>
          )}
        </group>
      )}
    </group>
  );
};

class WebGLErrorBoundary extends Component<{ fallback: React.ReactNode; children: React.ReactNode }, { hasError: boolean }> {
  state = { hasError: false };
  static getDerivedStateFromError() {
    return { hasError: true };
  }
  render() {
    if (this.state.hasError) return this.props.fallback;
    return this.props.children;
  }
}

const SceneContent: React.FC<{
  mode: DentureModelMode;
  archView: ArchViewMode;
  selected: ComponentKey | null;
  onSelect: (key: ComponentKey) => void;
  showHotspots: boolean;
  cameraGoal: CameraGoal | null;
  zoomCmd: ZoomCommand | null;
  showPedestal: boolean;
}> = (props) => {
  const controlsRef = useRef<any>(null);
  return (
    <>
      <color attach="background" args={['#F1ECE2']} />
      <ambientLight intensity={0.46} color="#FFFBF4" />
      <directionalLight position={[4.5, 6.4, 5.2]} intensity={1.6} color="#FFF9EE" castShadow shadow-mapSize={[1024, 1024]} />
      <directionalLight position={[-4.5, 3.0, -3.5]} intensity={0.72} color="#DFF0EC" />
      <hemisphereLight args={['#FFFFFF', '#DFD9CB', 0.52]} />

      <Environment resolution={256} frames={1}>
        <Lightformer intensity={2.4} position={[0, 6, 4]} scale={[10, 4, 1]} color="#FFFFFF" />
        <Lightformer intensity={1.5} position={[-6, 2, 2]} rotation={[0, Math.PI / 2, 0]} scale={[6, 6, 1]} color="#E7F3EF" />
        <Lightformer intensity={1.7} position={[6, 3, -4]} rotation={[0, -Math.PI / 2, 0]} scale={[6, 4, 1]} color="#FFF5E6" />
        <Lightformer intensity={0.9} position={[0, -4, 0]} rotation={[-Math.PI / 2, 0, 0]} scale={[14, 14, 1]} color="#DFD9CC" />
      </Environment>

      <DentureAssembly
        mode={props.mode}
        archView={props.archView}
        selected={props.selected}
        onSelect={props.onSelect}
        showHotspots={props.showHotspots}
      />

      {props.showPedestal && <StudioPedestal />}
      <ContactShadows position={[0, -1.56, -0.1]} opacity={0.30} scale={7.5} blur={2.4} far={4.0} color="#174C49" />
      <OrbitControls
        ref={controlsRef}
        enablePan={false}
        minDistance={2.55}
        maxDistance={8.8}
        dampingFactor={0.07}
        enableDamping
      />
      <CameraRig goal={props.cameraGoal} zoomCmd={props.zoomCmd} controlsRef={controlsRef} />
    </>
  );
};

export const DentureStudio: React.FC<{
  initialMode?: DentureModelMode;
  compact?: boolean;
  variant?: 'studio' | 'hero' | 'compact';
  onOpenFullStudio?: () => void;
}> = ({ initialMode = 'complete', compact = false, variant, onOpenFullStudio }) => {
  const effectiveVariant = variant || (compact ? 'compact' : 'studio');
  const [mode, setMode] = useState<DentureModelMode>(initialMode);
  const [archView, setArchView] = useState<ArchViewMode>(initialMode === 'rpd' ? 'upper' : 'open');
  const [selected, setSelected] = useState<ComponentKey>(initialMode === 'rpd' ? 'clasp' : 'tooth');
  const [showHotspots, setShowHotspots] = useState(effectiveVariant !== 'hero');
  const [cameraGoal, setCameraGoal] = useState<CameraGoal | null>(null);
  const [zoomCmd, setZoomCmd] = useState<ZoomCommand | null>(null);
  const [guides, setGuides] = useState<Record<string, EducationItem>>({});
  const zoomSeq = useRef(0);

  useEffect(() => {
    setMode(initialMode);
    setArchView(initialMode === 'rpd' ? 'upper' : 'open');
    setSelected(initialMode === 'rpd' ? 'clasp' : 'tooth');
  }, [initialMode]);

  useEffect(() => {
    apiRequest<EducationItem[]>('/education?category=3d_component')
      .then((items) => {
        const map: Record<string, EducationItem> = {};
        for (const it of items) {
          if (it.component_key) map[it.component_key] = it;
        }
        setGuides(map);
      })
      .catch(() => {});
  }, []);

  const triggerZoom = (factor: number) => {
    zoomSeq.current += 1;
    setZoomCmd({ seq: zoomSeq.current, factor });
  };

  const resetView = (targetMode = mode) => {
    setCameraGoal(
      targetMode === 'rpd'
        ? { pos: [3.25, 2.3, 4.05], target: [0, 0.16, -0.08] }
        : { pos: [3.55, 1.32, 5.35], target: [0, -0.1, -0.05] },
    );
  };

  const switchMode = (m: DentureModelMode) => {
    setMode(m);
    if (m === 'rpd') {
      setArchView('upper');
      setSelected('clasp');
    } else {
      setArchView('open');
      setSelected('tooth');
    }
    resetView(m);
  };

  const activeGuide = guides[selected];
  const fallback = COMPONENT_META[selected];
  const availableComponents: ComponentKey[] =
    mode === 'rpd' ? ['tooth', 'gum_base', 'clasp', 'major_connector'] : ['tooth', 'gum_base'];

  const fallbackPanel = (
    <div className="h-full min-h-[280px] flex flex-col items-center justify-center p-6 text-center d360-studio-backdrop">
      <Layers className="w-10 h-10 text-deep-teal mb-3" />
      <h3 className="text-sm font-semibold text-charcoal">Interactive 3D view unavailable</h3>
      <p className="mt-1 text-xs text-muted-grey max-w-xs">
        WebGL rendering is unavailable on this browser context. Use the anatomy buttons to inspect care guidance.
      </p>
    </div>
  );

  /* HERO EMBED VARIANT — embedded right inside the Patient Dashboard Deep Teal Hero */
  if (effectiveVariant === 'hero') {
    return (
      <div className="rounded-[20px] bg-white border border-white/25 shadow-elevated overflow-hidden text-charcoal flex flex-col h-full">
        <div className="px-4 py-3 flex items-center justify-between gap-2 border-b border-warm-border bg-warm-ivory">
          <div className="min-w-0">
            <h3 className="font-display text-sm font-bold text-charcoal leading-tight">3D Denture Studio</h3>
            <p className="text-[11px] text-muted-grey">Drag 360° · Scroll to zoom</p>
          </div>
          {onOpenFullStudio && (
            <button
              type="button"
              onClick={onOpenFullStudio}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-light-mint border border-mint-border text-[11px] font-semibold text-deep-teal hover:bg-[#d8ebe4] transition shrink-0"
            >
              Full view
              <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <div className="relative h-[235px] sm:h-[260px] w-full d360-studio-backdrop">
          <WebGLErrorBoundary fallback={fallbackPanel}>
            <Suspense fallback={fallbackPanel}>
              <Canvas
                shadows
                dpr={[1, 2]}
                camera={{
                  position: initialMode === 'rpd' ? [3.25, 2.3, 4.05] : [3.55, 1.32, 5.35],
                  fov: 36,
                  near: 0.1,
                  far: 50,
                }}
              >
                <SceneContent
                  mode={mode}
                  archView={archView}
                  selected={selected}
                  onSelect={(k) => setSelected(k)}
                  showHotspots={showHotspots}
                  cameraGoal={cameraGoal}
                  zoomCmd={zoomCmd}
                  showPedestal
                />
              </Canvas>
            </Suspense>
          </WebGLErrorBoundary>

          {/* Compact floating zoom & reset controls */}
          <div className="absolute bottom-2.5 right-2.5 flex items-center gap-1 bg-white/95 border border-warm-border rounded-xl p-1 shadow-sm">
            <button
              type="button"
              onClick={() => triggerZoom(0.78)}
              aria-label="Zoom in 3D denture"
              className="w-7 h-7 rounded-lg flex items-center justify-center text-charcoal hover:bg-soft-cream"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => triggerZoom(1.26)}
              aria-label="Zoom out 3D denture"
              className="w-7 h-7 rounded-lg flex items-center justify-center text-charcoal hover:bg-soft-cream"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => resetView()}
              aria-label="Reset 3D view"
              className="w-7 h-7 rounded-lg flex items-center justify-center text-charcoal hover:bg-soft-cream"
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
          </div>

          <button
            type="button"
            onClick={() => setShowHotspots((s) => !s)}
            className="absolute bottom-2.5 left-2.5 inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-white/95 border border-warm-border text-[11px] font-semibold text-charcoal shadow-sm hover:bg-soft-cream"
          >
            {showHotspots ? <EyeOff className="w-3 h-3" /> : <Eye className="w-3 h-3" />}
            {showHotspots ? 'Hide tags' : 'Hotspots'}
          </button>
        </div>

        <div className="p-3 bg-white border-t border-warm-border space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="inline-flex p-0.5 rounded-lg bg-soft-cream border border-warm-border" role="group" aria-label="Denture type">
              <button
                type="button"
                onClick={() => switchMode('complete')}
                className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition ${
                  mode === 'complete' ? 'bg-deep-teal text-white' : 'text-muted-grey hover:text-charcoal'
                }`}
              >
                Complete
              </button>
              <button
                type="button"
                onClick={() => switchMode('rpd')}
                className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition ${
                  mode === 'rpd' ? 'bg-deep-teal text-white' : 'text-muted-grey hover:text-charcoal'
                }`}
              >
                RPD
              </button>
            </div>

            {mode === 'complete' ? (
              <div className="inline-flex gap-1" role="group" aria-label="Select arch">
                {(['upper', 'lower', 'open'] as ArchViewMode[]).map((v) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => setArchView(v)}
                    className={`px-2 py-1 rounded-lg text-[11px] font-semibold capitalize border transition ${
                      archView === v
                        ? 'bg-light-mint border-mint-border text-deep-teal'
                        : 'bg-white border-warm-border text-muted-grey hover:text-charcoal'
                    }`}
                  >
                    {v === 'open' ? 'Both' : v}
                  </button>
                ))}
              </div>
            ) : (
              <span className="text-[11px] font-medium text-muted-grey">Upper Kennedy III arch</span>
            )}
          </div>

          <div className="rounded-xl bg-soft-cream/75 border border-warm-border px-3 py-2 flex items-start justify-between gap-2">
            <div className="min-w-0">
              <p className="text-[11px] font-bold text-deep-teal leading-tight">{fallback.label}</p>
              <p className="text-[11px] text-charcoal/[0.85] leading-snug mt-0.5 line-clamp-2">
                {activeGuide?.summary || fallback.fallbackSummary}
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  /* FULL STUDIO & COMPACT VARIANTS */
  return (
    <div className="space-y-4">
      {effectiveVariant === 'studio' && (
        <div className="d360-hero-surface rounded-[22px] p-5 sm:px-7 sm:py-5 text-white flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-hero">
          <div className="flex items-start gap-3.5">
            <div className="w-11 h-11 rounded-2xl bg-white/[0.14] border border-white/20 flex items-center justify-center shrink-0">
              <Box className="w-5 h-5 text-light-mint" />
            </div>
            <div>
              <h2 className="font-display text-xl sm:text-2xl font-bold tracking-tight leading-tight">
                Interactive 3D Denture Studio
              </h2>
              <p className="text-sm text-light-mint/90 mt-0.5">
                Rotate 360°, switch complete acrylic or cobalt-chromium RPD models, and inspect daily care protocols.
              </p>
            </div>
          </div>
          <div className="inline-flex p-1 rounded-xl bg-dark-forest/[0.55] border border-white/15 shrink-0" role="group" aria-label="Denture type">
            <button
              type="button"
              onClick={() => switchMode('complete')}
              className={`px-4 py-2 rounded-lg text-xs font-semibold transition ${
                mode === 'complete' ? 'bg-white text-deep-teal shadow-sm' : 'text-light-mint hover:text-white'
              }`}
            >
              Complete Denture
            </button>
            <button
              type="button"
              onClick={() => switchMode('rpd')}
              className={`px-4 py-2 rounded-lg text-xs font-semibold transition ${
                mode === 'rpd' ? 'bg-white text-deep-teal shadow-sm' : 'text-light-mint hover:text-white'
              }`}
            >
              Partial (RPD)
            </button>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        <div className="lg:col-span-8 flex flex-col rounded-[22px] border border-warm-border d360-studio-backdrop overflow-hidden shadow-card">
          {/* Compact header bar when not full studio */}
          {effectiveVariant === 'compact' && (
            <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 bg-white border-b border-warm-border">
              <div className="inline-flex p-0.5 rounded-lg bg-soft-cream border border-warm-border" role="group" aria-label="Denture type">
                <button
                  type="button"
                  onClick={() => switchMode('complete')}
                  className={`px-3 py-1.5 rounded-md text-xs font-semibold transition ${
                    mode === 'complete' ? 'bg-deep-teal text-white' : 'text-muted-grey hover:text-charcoal'
                  }`}
                >
                  Complete Denture
                </button>
                <button
                  type="button"
                  onClick={() => switchMode('rpd')}
                  className={`px-3 py-1.5 rounded-md text-xs font-semibold transition ${
                    mode === 'rpd' ? 'bg-deep-teal text-white' : 'text-muted-grey hover:text-charcoal'
                  }`}
                >
                  Partial (RPD)
                </button>
              </div>
              <span className="text-xs text-muted-grey">360° interactive PBR model</span>
            </div>
          )}

          <div className={`relative w-full flex-1 ${effectiveVariant === 'compact' ? 'min-h-[340px] sm:min-h-[400px]' : 'min-h-[400px] sm:min-h-[520px]'}`}>
            <WebGLErrorBoundary fallback={fallbackPanel}>
              <Suspense fallback={fallbackPanel}>
                <Canvas
                  shadows
                  dpr={[1, 2]}
                  camera={{
                    position: initialMode === 'rpd' ? [3.25, 2.3, 4.05] : [3.55, 1.32, 5.35],
                    fov: 35,
                    near: 0.1,
                    far: 50,
                  }}
                >
                  <SceneContent
                    mode={mode}
                    archView={archView}
                    selected={selected}
                    onSelect={(k) => setSelected(k)}
                    showHotspots={showHotspots}
                    cameraGoal={cameraGoal}
                    zoomCmd={zoomCmd}
                    showPedestal
                  />
                </Canvas>
              </Suspense>
            </WebGLErrorBoundary>

            {/* Floating top toolbar */}
            <div className="absolute top-3.5 left-3.5 right-3.5 flex flex-wrap items-center justify-between gap-2 pointer-events-none">
              <div className="pointer-events-auto flex flex-wrap items-center gap-1.5">
                {mode === 'complete' ? (
                  <div className="inline-flex items-center gap-1 p-1 rounded-xl bg-white/95 border border-warm-border shadow-sm" role="group" aria-label="Arch selection">
                    {(['open', 'closed', 'upper', 'lower'] as ArchViewMode[]).map((v) => (
                      <button
                        key={v}
                        type="button"
                        onClick={() => setArchView(v)}
                        className={`px-3 py-1 rounded-lg text-xs font-semibold capitalize transition ${
                          archView === v ? 'bg-deep-teal text-white' : 'text-muted-grey hover:text-charcoal'
                        }`}
                      >
                        {v}
                      </button>
                    ))}
                  </div>
                ) : (
                  <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/95 border border-warm-border text-xs font-semibold text-charcoal shadow-sm">
                    Upper Kennedy Class III Partial
                  </span>
                )}
              </div>

              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/95 border border-mint-border text-xs font-semibold text-deep-teal shadow-sm">
                <span className="w-2 h-2 rounded-full bg-emerald" aria-hidden="true" />
                360° Studio Active
              </span>
            </div>

            {/* Floating bottom camera & zoom toolbar */}
            <div className="absolute bottom-3.5 left-3.5 right-3.5 flex justify-center pointer-events-none">
              <div className="pointer-events-auto flex flex-wrap items-center justify-center gap-1 px-2 py-1.5 rounded-2xl bg-white/95 border border-warm-border shadow-elevated">
                <button
                  type="button"
                  onClick={() => setCameraGoal({ pos: [0, 0.45, 5.2], target: [0, 0, 0.3] })}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold text-charcoal hover:bg-soft-cream transition"
                >
                  Front Smile
                </button>
                <button
                  type="button"
                  onClick={() => setCameraGoal({ pos: [0, 4.5, 1.5], target: [0, 0.2, -0.1] })}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold text-charcoal hover:bg-soft-cream transition"
                >
                  Palatal View
                </button>
                {mode === 'rpd' && (
                  <button
                    type="button"
                    onClick={() => {
                      setSelected('clasp');
                      setCameraGoal({ pos: [2.85, 1.15, 0.7], target: [1.05, 0.25, -0.3] });
                    }}
                    className="px-3 py-1.5 rounded-xl text-xs font-semibold text-deep-teal bg-light-mint hover:bg-[#d8ebe4] transition"
                  >
                    Clasp Close-Up
                  </button>
                )}
                <span className="h-5 w-px bg-warm-border mx-1 hidden sm:block" aria-hidden="true" />
                <button
                  type="button"
                  onClick={() => triggerZoom(0.78)}
                  aria-label="Zoom in"
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold text-charcoal hover:bg-soft-cream"
                >
                  <ZoomIn className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">Zoom +</span>
                </button>
                <button
                  type="button"
                  onClick={() => triggerZoom(1.26)}
                  aria-label="Zoom out"
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold text-charcoal hover:bg-soft-cream"
                >
                  <ZoomOut className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">Zoom −</span>
                </button>
                <button
                  type="button"
                  onClick={() => setShowHotspots((s) => !s)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold text-charcoal hover:bg-soft-cream"
                >
                  {showHotspots ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                  <span className="hidden sm:inline">Labels</span>
                </button>
                <button
                  type="button"
                  onClick={() => resetView()}
                  aria-label="Reset camera view"
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold text-charcoal hover:bg-soft-cream"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">Reset</span>
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Anatomy & Care Protocol Rail */}
        <aside className="lg:col-span-4 flex flex-col rounded-[22px] border border-warm-border bg-white shadow-card overflow-hidden">
          <div className="p-5 border-b border-warm-border bg-soft-cream/70">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-light-mint border border-mint-border text-[11px] font-semibold text-deep-teal">
                {mode === 'complete' ? 'Complete Denture' : 'RPD Prosthesis'}
              </span>
              <span className="text-xs text-muted-grey tabular-nums">{availableComponents.length} parts</span>
            </div>
            <h3 className="mt-2.5 font-display text-lg font-bold text-charcoal flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-deep-teal" aria-hidden="true" />
              Anatomy & Care Guide
            </h3>
            <p className="mt-1 text-xs text-muted-grey leading-relaxed">
              Click any hotspot on the 3D prosthesis or pick a component below.
              {mode === 'rpd' && ' Translucent teeth represent your natural anchor teeth.'}
            </p>
            <div className="mt-3.5 grid grid-cols-2 gap-2">
              {availableComponents.map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setSelected(key)}
                  className={`text-left px-3 py-2.5 rounded-xl border text-xs font-semibold transition-all ${
                    selected === key
                      ? 'bg-light-mint border-deep-teal text-deep-teal shadow-sm'
                      : 'bg-white border-warm-border text-charcoal hover:bg-warm-ivory'
                  }`}
                >
                  {COMPONENT_META[key].label}
                </button>
              ))}
            </div>
          </div>

          <div className="p-5 flex-1 flex flex-col justify-between gap-4">
            <div className="space-y-4">
              <div>
                <h4 className="font-display text-base font-bold text-charcoal leading-snug">
                  {activeGuide?.title || fallback.fallbackTitle}
                </h4>
                <p className="mt-1.5 text-sm font-semibold text-deep-teal leading-snug">
                  {activeGuide?.summary || fallback.fallbackSummary}
                </p>
                <p className="mt-2.5 text-sm leading-relaxed text-muted-grey">
                  {activeGuide?.body || fallback.fallbackBody}
                </p>
              </div>

              <div className="space-y-2.5">
                <div className="rounded-xl bg-warm-ivory border border-warm-border p-3 flex items-start gap-2.5">
                  <Brush className="w-4 h-4 text-deep-teal mt-0.5 shrink-0" aria-hidden="true" />
                  <p className="text-xs text-charcoal leading-relaxed">
                    <strong>Brushing:</strong> {fallback.tipBrush}
                  </p>
                </div>
                <div className="rounded-xl bg-warm-ivory border border-warm-border p-3 flex items-start gap-2.5">
                  <Droplets className="w-4 h-4 text-emerald mt-0.5 shrink-0" aria-hidden="true" />
                  <p className="text-xs text-charcoal leading-relaxed">
                    <strong>Soaking:</strong> {fallback.tipSoak}
                  </p>
                </div>
              </div>
            </div>

            <div className="rounded-xl bg-soft-cream/[0.85] border border-warm-border p-3.5 flex items-start gap-2.5 text-xs text-muted-grey leading-relaxed">
              <ShieldCheck className="w-4 h-4 text-emerald mt-0.5 shrink-0" aria-hidden="true" />
              <span>
                {activeGuide?.disclaimer ||
                  'Educational guidance only — not a diagnosis. Always follow your dentist’s personalized instructions.'}
              </span>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
};
