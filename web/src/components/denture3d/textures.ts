import * as THREE from 'three';

function seededRand(seed: number): () => number {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

export interface ProceduralMaterialMaps {
  gumColor: THREE.CanvasTexture;
  gumBump: THREE.CanvasTexture;
  toothColor: THREE.CanvasTexture;
  toothBump: THREE.CanvasTexture;
  metalBump: THREE.CanvasTexture;
  dispose: () => void;
}

export function createDentureTextureMaps(): ProceduralMaterialMaps {
  const rand = seededRand(40219);

  // 1. Gingival / PMMA Acrylic Color + Stippling Bump Map
  const gumCanvas = document.createElement('canvas');
  gumCanvas.width = 512;
  gumCanvas.height = 512;
  const gctx = gumCanvas.getContext('2d')!;

  const baseGrad = gctx.createLinearGradient(0, 0, 0, 512);
  baseGrad.addColorStop(0.0, '#D48A8A');
  baseGrad.addColorStop(0.45, '#DC9695');
  baseGrad.addColorStop(0.82, '#E4A8A6');
  baseGrad.addColorStop(1.0, '#D88D8D');
  gctx.fillStyle = baseGrad;
  gctx.fillRect(0, 0, 512, 512);

  // Subtle PMMA acrylic fiber mottling and delicate vessels
  for (let i = 0; i < 650; i++) {
    const x = rand() * 512;
    const y = rand() * 512;
    const r = 1 + rand() * 4.5;
    gctx.fillStyle = rand() > 0.5 ? 'rgba(182, 92, 98, 0.08)' : 'rgba(246, 208, 204, 0.12)';
    gctx.beginPath();
    gctx.arc(x, y, r, 0, Math.PI * 2);
    gctx.fill();
  }
  // Fine acrylic veins
  gctx.lineWidth = 0.7;
  for (let i = 0; i < 85; i++) {
    gctx.strokeStyle = `rgba(176, 70, 78, ${0.07 + rand() * 0.09})`;
    gctx.beginPath();
    let x = rand() * 512;
    let y = rand() * 512;
    gctx.moveTo(x, y);
    for (let s = 0; s < 5; s++) {
      x += (rand() - 0.5) * 32;
      y += (rand() - 0.5) * 26;
      gctx.lineTo(x, y);
    }
    gctx.stroke();
  }

  const bumpCanvas = document.createElement('canvas');
  bumpCanvas.width = 512;
  bumpCanvas.height = 512;
  const bctx = bumpCanvas.getContext('2d')!;
  bctx.fillStyle = '#808080';
  bctx.fillRect(0, 0, 512, 512);
  // Orange-peel stippling typical of healthy keratinized gingiva
  for (let i = 0; i < 2400; i++) {
    const x = rand() * 512;
    const y = rand() * 512;
    const r = 0.9 + rand() * 2.1;
    const v = Math.floor(105 + rand() * 48);
    bctx.fillStyle = `rgb(${v},${v},${v})`;
    bctx.beginPath();
    bctx.arc(x, y, r, 0, Math.PI * 2);
    bctx.fill();
  }

  const gumColor = new THREE.CanvasTexture(gumCanvas);
  gumColor.colorSpace = THREE.SRGBColorSpace;
  gumColor.wrapS = gumColor.wrapT = THREE.RepeatWrapping;
  gumColor.repeat.set(2, 1.5);

  const gumBump = new THREE.CanvasTexture(bumpCanvas);
  gumBump.wrapS = gumBump.wrapT = THREE.RepeatWrapping;
  gumBump.repeat.set(3, 2);

  // 2. Tooth Enamel Vita A2 gradient + micro perikymata
  const tCanvas = document.createElement('canvas');
  tCanvas.width = 256;
  tCanvas.height = 256;
  const tctx = tCanvas.getContext('2d')!;
  const tg = tctx.createLinearGradient(0, 0, 0, 256);
  tg.addColorStop(0.0, '#E8DEC7'); // warmer cervical margin near gum
  tg.addColorStop(0.35, '#F3EDE0');
  tg.addColorStop(0.85, '#F8F5EE');
  tg.addColorStop(1.0, '#EAE6DC'); // subtly translucent incisal edge
  tctx.fillStyle = tg;
  tctx.fillRect(0, 0, 256, 256);
  for (let y = 0; y < 256; y += 6) {
    tctx.fillStyle = `rgba(215, 204, 184, ${0.03 + rand() * 0.04})`;
    tctx.fillRect(0, y, 256, 2);
  }
  const toothColor = new THREE.CanvasTexture(tCanvas);
  toothColor.colorSpace = THREE.SRGBColorSpace;

  const tbCanvas = document.createElement('canvas');
  tbCanvas.width = 256;
  tbCanvas.height = 256;
  const tbctx = tbCanvas.getContext('2d')!;
  tbctx.fillStyle = '#808080';
  tbctx.fillRect(0, 0, 256, 256);
  for (let x = 0; x < 256; x += 4) {
    const v = Math.floor(122 + rand() * 14);
    tbctx.fillStyle = `rgb(${v},${v},${v})`;
    tbctx.fillRect(x, 0, 2, 256);
  }
  const toothBump = new THREE.CanvasTexture(tbCanvas);

  // 3. Satin-brushed Cobalt-Chrome Alloy Bump Map
  const mCanvas = document.createElement('canvas');
  mCanvas.width = 256;
  mCanvas.height = 256;
  const mctx = mCanvas.getContext('2d')!;
  mctx.fillStyle = '#808080';
  mctx.fillRect(0, 0, 256, 256);
  for (let y = 0; y < 256; y += 2) {
    const v = Math.floor(116 + rand() * 24);
    mctx.fillStyle = `rgb(${v},${v},${v})`;
    mctx.fillRect(0, y, 256, 1);
  }
  const metalBump = new THREE.CanvasTexture(mCanvas);
  metalBump.wrapS = metalBump.wrapT = THREE.RepeatWrapping;

  return {
    gumColor,
    gumBump,
    toothColor,
    toothBump,
    metalBump,
    dispose: () => {
      gumColor.dispose();
      gumBump.dispose();
      toothColor.dispose();
      toothBump.dispose();
      metalBump.dispose();
    },
  };
}
