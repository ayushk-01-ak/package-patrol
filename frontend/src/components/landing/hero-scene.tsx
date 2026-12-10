"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";

const smooth = (k: number) => k * k * (3 - 2 * k);

/**
 * A warm take on Lumen's persistent WebGL scene: a faceted liquid-chrome core,
 * two glass orbit rings, and a particle field morphing halo -> globe -> fabric.
 */
export function HeroScene({ className }: { className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const compact = window.innerWidth < 820;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        canvas,
        alpha: true,
        antialias: true,
        powerPreference: "high-performance",
      });
    } catch {
      return;
    }

    renderer.setClearColor(0x000000, 0);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, compact ? 1.5 : 1.8));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
    camera.position.set(0, 0, 4.9);

    // Studio environment: warm softboxes so the chrome picks up amber reflections.
    const envCanvas = document.createElement("canvas");
    envCanvas.width = 512;
    envCanvas.height = 256;
    const ctx = envCanvas.getContext("2d");
    if (!ctx) {
      renderer.dispose();
      return;
    }
    ctx.fillStyle = "#06070a";
    ctx.fillRect(0, 0, 512, 256);
    const base = ctx.createLinearGradient(0, 0, 512, 256);
    base.addColorStop(0, "#2b1a11");
    base.addColorStop(0.36, "#ff8a4c");
    base.addColorStop(0.62, "#191a22");
    base.addColorStop(1, "#07080b");
    ctx.fillStyle = base;
    ctx.fillRect(0, 0, 512, 256);

    const blob = (x: number, y: number, r: number, color: string) => {
      const g = ctx.createRadialGradient(x, y, 0, x, y, r);
      g.addColorStop(0, color);
      g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 512, 256);
    };
    blob(120, 54, 150, "rgba(255,246,235,0.95)");
    blob(408, 196, 130, "rgba(255,122,50,0.8)");
    blob(430, 40, 96, "rgba(150,180,220,0.42)");

    const envTexture = new THREE.CanvasTexture(envCanvas);
    envTexture.mapping = THREE.EquirectangularReflectionMapping;
    envTexture.colorSpace = THREE.SRGBColorSpace;

    const pmrem = new THREE.PMREMGenerator(renderer);
    const envMap = pmrem.fromEquirectangular(envTexture).texture;
    scene.environment = envMap;

    // Core
    const coreGeometry = new THREE.IcosahedronGeometry(1.14, compact ? 3 : 4);
    const coreMaterial = new THREE.MeshStandardMaterial({
      color: 0x17181f,
      metalness: 1,
      roughness: 0.16,
      envMapIntensity: 1.45,
    });
    const core = new THREE.Mesh(coreGeometry, coreMaterial);
    scene.add(core);

    const basePositions = Float32Array.from(
      coreGeometry.attributes.position.array as Float32Array,
    );

    // Orbit rings
    const ringA = new THREE.Mesh(
      new THREE.TorusGeometry(1.78, 0.0045, 4, 240),
      new THREE.MeshBasicMaterial({
        color: 0xff9a5c,
        transparent: true,
        opacity: 0.5,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    ringA.rotation.set(1.28, -0.18, 0.16);
    scene.add(ringA);

    const ringB = new THREE.Mesh(
      new THREE.TorusGeometry(2.12, 0.0028, 4, 240),
      new THREE.MeshBasicMaterial({
        color: 0xff6a2b,
        transparent: true,
        opacity: 0.24,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    ringB.rotation.set(1.62, 0.4, -0.3);
    scene.add(ringB);

    // Particle field: halo -> globe -> fabric
    const count = compact ? 1400 : 3000;
    const halo = new Float32Array(count * 3);
    const globe = new Float32Array(count * 3);
    const fabric = new Float32Array(count * 3);
    const positions = new Float32Array(count * 3);

    for (let i = 0; i < count; i++) {
      const i3 = i * 3;

      const angle = Math.random() * Math.PI * 2;
      const ringRadius = 1.92 + (Math.random() - 0.5) * 0.22;
      halo[i3] = Math.cos(angle) * ringRadius;
      halo[i3 + 1] = (Math.random() - 0.5) * 0.12;
      halo[i3 + 2] = Math.sin(angle) * ringRadius;

      const u = Math.random() * 2 - 1;
      const theta = Math.random() * Math.PI * 2;
      const s = Math.sqrt(1 - u * u);
      const globeRadius = 1.52 + Math.random() * 0.05;
      globe[i3] = Math.cos(theta) * s * globeRadius;
      globe[i3 + 1] = u * globeRadius;
      globe[i3 + 2] = Math.sin(theta) * s * globeRadius;

      const fx = (Math.random() - 0.5) * 4.6;
      const fz = (Math.random() - 0.5) * 4.6;
      fabric[i3] = fx;
      fabric[i3 + 1] = Math.sin(fx * 1.3) * 0.14 + Math.cos(fz * 1.05) * 0.14;
      fabric[i3 + 2] = fz;
    }

    positions.set(halo);
    const particleGeometry = new THREE.BufferGeometry();
    particleGeometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    const particleMaterial = new THREE.PointsMaterial({
      color: 0xffb27a,
      size: compact ? 0.016 : 0.012,
      transparent: true,
      opacity: 0.85,
      sizeAttenuation: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    const particles = new THREE.Points(particleGeometry, particleMaterial);
    scene.add(particles);

    // Keep the scene readable on the white theme too.
    const applyTheme = () => {
      const light = document.documentElement.dataset.theme === "light";
      particleMaterial.color.set(light ? 0xb44d10 : 0xffb27a);
      particleMaterial.opacity = light ? 0.5 : 0.85;
      particleMaterial.blending = light ? THREE.NormalBlending : THREE.AdditiveBlending;
      particleMaterial.needsUpdate = true;
      (ringA.material as THREE.MeshBasicMaterial).color.set(light ? 0xc2530f : 0xff9a5c);
      (ringB.material as THREE.MeshBasicMaterial).color.set(light ? 0xd1743a : 0xff6a2b);
      coreMaterial.color.set(light ? 0x8f8981 : 0x17181f);
      coreMaterial.envMapIntensity = light ? 1.15 : 1.45;
    };
    applyTheme();
    const themeObserver = new MutationObserver(applyTheme);
    themeObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });

    // Interaction + layout
    const pointer = { x: 0, y: 0 };
    const onPointerMove = (event: PointerEvent) => {
      pointer.x = (event.clientX / window.innerWidth) * 2 - 1;
      pointer.y = -((event.clientY / window.innerHeight) * 2 - 1);
    };
    window.addEventListener("pointermove", onPointerMove, { passive: true });

    const resize = () => {
      const width = canvas.clientWidth || 1;
      const height = canvas.clientHeight || 1;
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    };
    resize();

    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(canvas);

    const clock = new THREE.Clock();
    let frame = 0;
    let visible = true;

    const intersection = new IntersectionObserver(
      ([entry]) => {
        visible = entry.isIntersecting;
      },
      { threshold: 0 },
    );
    intersection.observe(canvas);

    const positionAttribute = coreGeometry.attributes.position as THREE.BufferAttribute;
    const pointAttribute = particleGeometry.attributes.position as THREE.BufferAttribute;

    const render = () => {
      const t = clock.getElapsedTime();

      core.rotation.y = t * 0.11;
      core.rotation.x = Math.sin(t * 0.19) * 0.14;

      const array = positionAttribute.array as Float32Array;
      for (let i = 0; i < positionAttribute.count; i++) {
        const i3 = i * 3;
        const x = basePositions[i3];
        const y = basePositions[i3 + 1];
        const z = basePositions[i3 + 2];
        const wobble =
          1 +
          0.042 * Math.sin(x * 2.7 + t * 0.85) * Math.sin(y * 2.3 - t * 0.62) +
          0.026 * Math.sin(z * 3.2 + t * 1.15);
        array[i3] = x * wobble;
        array[i3 + 1] = y * wobble;
        array[i3 + 2] = z * wobble;
      }
      positionAttribute.needsUpdate = true;
      coreGeometry.computeVertexNormals();

      const segment = (t % 27) / 9;
      let wa = 0;
      let wb = 0;
      let wc = 0;
      if (segment < 1) {
        const k = smooth(segment);
        wa = 1 - k;
        wb = k;
      } else if (segment < 2) {
        const k = smooth(segment - 1);
        wb = 1 - k;
        wc = k;
      } else {
        const k = smooth(segment - 2);
        wc = 1 - k;
        wa = k;
      }

      const pointArray = pointAttribute.array as Float32Array;
      for (let i = 0; i < count; i++) {
        const i3 = i * 3;
        pointArray[i3] = halo[i3] * wa + globe[i3] * wb + fabric[i3] * wc;
        pointArray[i3 + 1] =
          halo[i3 + 1] * wa + globe[i3 + 1] * wb + (fabric[i3 + 1] + Math.sin(t * 0.6 + i * 0.05) * 0.03) * wc;
        pointArray[i3 + 2] = halo[i3 + 2] * wa + globe[i3 + 2] * wb + fabric[i3 + 2] * wc;
      }
      pointAttribute.needsUpdate = true;

      particles.rotation.y = t * 0.035;
      ringA.rotation.z = 0.16 + t * 0.045;
      ringB.rotation.z = -0.3 - t * 0.03;

      camera.position.x += (pointer.x * 0.34 - camera.position.x) * 0.035;
      camera.position.y += (pointer.y * 0.2 - camera.position.y) * 0.035;
      camera.lookAt(0, 0, 0);

      renderer.render(scene, camera);
    };

    const loop = () => {
      if (visible) render();
      frame = requestAnimationFrame(loop);
    };

    if (reduced) {
      render();
    } else {
      frame = requestAnimationFrame(loop);
    }

    return () => {
      cancelAnimationFrame(frame);
      themeObserver.disconnect();
      intersection.disconnect();
      resizeObserver.disconnect();
      window.removeEventListener("pointermove", onPointerMove);
      scene.clear();
      coreGeometry.dispose();
      coreMaterial.dispose();
      (ringA.geometry as THREE.BufferGeometry).dispose();
      (ringA.material as THREE.Material).dispose();
      (ringB.geometry as THREE.BufferGeometry).dispose();
      (ringB.material as THREE.Material).dispose();
      particleGeometry.dispose();
      particleMaterial.dispose();
      envTexture.dispose();
      envMap.dispose();
      pmrem.dispose();
      renderer.dispose();
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className={className}
      style={{ width: "100%", height: "100%", display: "block" }}
    />
  );
}
