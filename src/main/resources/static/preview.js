import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export async function showModel(container, url) {
  const { scene: model } = await new GLTFLoader().loadAsync(url);
  const bounds = new THREE.Box3().setFromObject(model);
  const size = bounds.getSize(new THREE.Vector3()).length();
  if (!Number.isFinite(size) || size <= 0) throw new Error('В GLB отсутствует геометрия.');

  const center = bounds.getCenter(new THREE.Vector3());
  const display = new THREE.Group();
  display.add(model);
  model.position.sub(center);
  display.scale.setScalar(2 / size);
  const originalMaterials = new Map();
  model.traverse(object => {
    if (object.isMesh) originalMaterials.set(object, object.material);
  });
  const colorMaterial = new THREE.MeshStandardMaterial({ roughness: 0.8 });

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#eddfcb');
  scene.add(display, new THREE.HemisphereLight(0xfff8ec, 0x908168, 2.2));
  const key = new THREE.DirectionalLight(0xffffff, 2.5);
  key.position.set(3, 5, 4);
  scene.add(key);
  const grid = new THREE.GridHelper(16, 48, 0xac947d, 0xc3b09a);
  grid.position.y = -bounds.getSize(new THREE.Vector3()).y / size - 0.005;
  scene.add(grid);

  const camera = new THREE.PerspectiveCamera(36, 1, 0.01, 100);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const canvas = renderer.domElement;
  canvas.setAttribute('aria-label', 'Интерактивная 3D-модель');
  canvas.tabIndex = 0;
  container.append(canvas);
  const orbit = new OrbitControls(camera, canvas);
  orbit.minDistance = 1.1;
  orbit.maxDistance = 12;

  const render = () => renderer.render(scene, camera);
  orbit.addEventListener('change', render);
  const resize = () => {
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight, false);
    render();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(container);

  const reset = () => {
    camera.position.set(2.7, 1.55, 3.2);
    orbit.target.set(0, 0, 0);
    orbit.update();
    resize();
  };
  reset();
  canvas.addEventListener('keydown', event => {
    const angles = { ArrowLeft: -0.15, ArrowRight: 0.15 };
    if (event.key in angles) {
      event.preventDefault();
      camera.position.applyAxisAngle(camera.up, angles[event.key]);
      orbit.update();
    }
  });

  return {
    reset,
    setColor(color) {
      if (color) colorMaterial.color.set(color);
      for (const [mesh, material] of originalMaterials) {
        mesh.material = color ? colorMaterial : material;
      }
      render();
    },
    dispose() {
      observer.disconnect();
      orbit.dispose();
      for (const [mesh, material] of originalMaterials) mesh.material = material;
      colorMaterial.dispose();
      scene.traverse(object => {
        object.geometry?.dispose();
        const materials = Array.isArray(object.material) ? object.material : [object.material];
        materials.filter(Boolean).forEach(material => material.dispose());
      });
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
    }
  };
}
