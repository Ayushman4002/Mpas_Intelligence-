import { Canvas, useFrame, useLoader } from "@react-three/fiber";
import { Stars } from "@react-three/drei";
import { Suspense, useRef } from "react";
import * as THREE from "three";

const EARTH_TEXTURE = "https://threejs.org/examples/textures/planets/earth_atmos_2048.jpg";
const NORMAL_TEXTURE = "https://threejs.org/examples/textures/planets/earth_normal_2048.jpg";

function Earth() {
  const earthRef = useRef();
  const [colorMap, normalMap] = useLoader(THREE.TextureLoader, [EARTH_TEXTURE, NORMAL_TEXTURE]);

  colorMap.colorSpace = THREE.SRGBColorSpace;
  useFrame((_, delta) => {
    if (earthRef.current) earthRef.current.rotation.y += delta * 0.055;
  });

  return (
    <group ref={earthRef} rotation={[0.08, -0.45, 0.12]}>
      <mesh>
        <sphereGeometry args={[2.25, 96, 96]} />
        <meshStandardMaterial map={colorMap} normalMap={normalMap} roughness={1} metalness={0} />
      </mesh>
      <mesh scale={1.035}>
        <sphereGeometry args={[2.25, 96, 96]} />
        <meshBasicMaterial color="#398dff" transparent opacity={0.075} side={THREE.BackSide} />
      </mesh>
    </group>
  );
}

export default function EarthScene() {
  return (
    <div className="earth-scene" aria-hidden="true">
      <Canvas camera={{ position: [0, 0, 7.1], fov: 42 }} dpr={[1, 1.7]}>
        <ambientLight intensity={0.72} />
        <directionalLight position={[-4, 3, 5]} intensity={2.2} color="#d7eaff" />
        <pointLight position={[2, -2, -3]} intensity={0.7} color="#1677ff" />
        <Stars radius={90} depth={55} count={1800} factor={3} saturation={0} fade speed={0.35} />
        <Suspense fallback={null}><Earth /></Suspense>
      </Canvas>
    </div>
  );
}
