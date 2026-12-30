import { type ThreeEvent, useFrame, useThree } from "@react-three/fiber";
import { type RefObject, useEffect, useImperativeHandle, useLayoutEffect, useMemo, useRef } from "react";
import {
  BufferGeometry,
  CanvasTexture,
  Color,
  ConeGeometry,
  CylinderGeometry,
  InstancedMesh,
  Object3D,
  PerspectiveCamera,
  SRGBColorSpace,
  Vector3,
} from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { MapSeat } from "@/lib/types";
import { type Hall, type Point, eyesAt, hallOf, rowAt, seatAt, stepSize } from "./hall3d";
import { hallRows } from "./seats";

// The same colours as the 2D map, with the taken ones a little lighter to stand out from the floor.
const COLOURS: Record<string, string> = {
  silver: "#c3c9d4",
  gold: "#f5b636",
  platinum: "#86d3ea",
  recliner: "#f09ac0",
  selected: "#f7efe2",
  processing: "#a394bb",
  booked: "#6f5f8a",
};
const NIGHT = "#140f1c";

/** Several boxes joined into one shape, so the whole hall is drawn in a few steps. */
function boxes(...parts: [size: Point, at: Point, tilt?: number][]): BufferGeometry {
  return mergeGeometries(
    parts.map(([size, at, tilt = 0]) =>
      new RoundedBoxGeometry(...size, 1, Math.min(...size) / 3).rotateX(tilt).translate(...at),
    ),
  );
}

const openSeat = () =>
  boxes(
    [[0.46, 0.14, 0.5], [0, 0.42, 0]],
    [[0.46, 0.66, 0.13], [0, 0.72, 0.27], 0.14],
    [[0.06, 0.34, 0.46], [-0.26, 0.42, 0.04]],
    [[0.06, 0.34, 0.46], [0.26, 0.42, 0.04]],
  );

/** A taken seat is folded and lower, so its state doesn't depend on colour. */
const foldedSeat = () =>
  boxes([[0.42, 0.4, 0.1], [0, 0.32, 0.12]], [[0.42, 0.34, 0.1], [0, 0.34, 0.27]]);

export interface SceneSeat {
  seat: MapSeat;
  look: string;
  free: boolean;
}

interface SeatsProps {
  hall: Hall;
  shape: BufferGeometry;
  seats: SceneSeat[];
  onPoint: (seat: MapSeat | null) => void;
  onPick: (seat: MapSeat) => void;
}

function Seats({ hall, shape, seats, onPoint, onPick }: SeatsProps) {
  const mesh = useRef<InstancedMesh>(null);
  const invalidate = useThree((state) => state.invalidate);
  useLayoutEffect(() => {
    const place = new Object3D();
    const colour = new Color();
    seats.forEach(({ seat, look }, index) => {
      place.position.set(...seatAt(hall, seat));
      place.updateMatrix();
      mesh.current!.setMatrixAt(index, place.matrix);
      mesh.current!.setColorAt(index, colour.set(COLOURS[look]!));
    });
    mesh.current!.instanceMatrix.needsUpdate = true;
    if (mesh.current!.instanceColor) mesh.current!.instanceColor.needsUpdate = true;
    mesh.current!.computeBoundingSphere();
    invalidate();
  }, [hall, seats, invalidate]);

  const under = (event: ThreeEvent<MouseEvent>) => seats[event.instanceId ?? -1]?.seat ?? null;
  return (
    <instancedMesh
      ref={mesh}
      args={[shape, undefined, seats.length]}
      onPointerMove={(event) => {
        event.stopPropagation();
        onPoint(under(event));
      }}
      onPointerOut={() => onPoint(null)}
      onClick={(event) => {
        event.stopPropagation();
        const seat = under(event);
        // A longer movement was turning the view, not choosing a seat.
        if (seat && event.delta < 8) onPick(seat);
      }}
    >
      <meshLambertMaterial />
    </instancedMesh>
  );
}

/** A picture with words on it, drawn by the browser with the site's own font. */
function words(text: string, width: number, height: number, ink: string, paper?: string) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const pen = canvas.getContext("2d")!;
  if (paper) {
    pen.fillStyle = paper;
    pen.fillRect(0, 0, width, height);
  }
  pen.fillStyle = ink;
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  let size = height * 0.6;
  const font = () => `800 ${size}px "Big Shoulders Display", "Arial Narrow", sans-serif`;
  pen.font = font();
  size = Math.min(size, (size * width * 0.86) / pen.measureText(text).width, height * 0.34 + (paper ? 0 : height));
  pen.font = font();
  pen.fillText(text, width / 2, height / 2);
  const picture = new CanvasTexture(canvas);
  picture.colorSpace = SRGBColorSpace;
  return picture;
}

function Room({ hall, rows, title }: { hall: Hall; rows: { at: number; label: string }[]; title: string }) {
  const { screen, width, depth } = hall;
  const wall = screen.middle[1] + screen.height / 2 + 1.2;
  const picture = useMemo(() => words(title.toUpperCase(), 1024, 465, "#1b1206", "#f7efe2"), [title]);
  const letters = rows.map((row) => row.label).join();
  const labels = useMemo(() => letters.split(",").map((letter) => words(letter, 64, 64, "#f7efe2")), [letters]);
  useEffect(() => () => picture.dispose(), [picture]);
  useEffect(() => () => labels.forEach((label) => label.dispose()), [labels]);

  // Marigold bulbs around the screen, like the site's marquee.
  const bulbs = useMemo(() => {
    const found: Point[] = [];
    const [half, top] = [screen.width / 2 + 0.3, screen.height + 0.6];
    const across = Math.round((half * 2) / 0.55);
    const up = Math.round(top / 0.55);
    for (let i = 0; i <= across; i++)
      for (const y of [0, top]) found.push([-half + (i * half * 2) / across, 0.7 + y, 0.05]);
    for (let i = 1; i < up; i++) for (const x of [-half, half]) found.push([x, 0.7 + (i * top) / up, 0.05]);
    return found;
  }, [screen]);

  return (
    <>
      <mesh position={[0, -0.05, depth / 2]} rotation-x={-Math.PI / 2}>
        <planeGeometry args={[width, depth]} />
        <meshLambertMaterial color="#1e1729" />
      </mesh>
      {rows.map(({ at, label }, index) => {
        const { y, z } = rowAt(at);
        return (
          <group key={at} position={[0, y, z]}>
            <mesh position={[0, -(y + stepSize.height) / 2, 0]}>
              <boxGeometry args={[width, y + stepSize.height - 0.01, stepSize.depth]} />
              <meshLambertMaterial color={index % 2 ? "#2b213a" : "#332745"} />
            </mesh>
            {[-1, 1].map((side) => (
              <sprite key={side} position={[side * (width / 2 - 0.75), 0.6, 0]} scale={0.8} raycast={() => null}>
                <spriteMaterial map={labels[index]} name={label} />
              </sprite>
            ))}
          </group>
        );
      })}
      <mesh position={[0, wall / 2, -0.15]}>
        <boxGeometry args={[width, wall, 0.2]} />
        <meshBasicMaterial color="#1e1729" />
      </mesh>
      <mesh position={[0, screen.middle[1], 0]}>
        <planeGeometry args={[screen.width, screen.height]} />
        <meshBasicMaterial map={picture} />
      </mesh>
      {[-1, 1].map((side) => (
        <mesh key={side} position={[(side * width) / 2, wall / 2, depth / 2]} rotation-y={(-side * Math.PI) / 2}>
          <planeGeometry args={[depth, wall]} />
          <meshLambertMaterial color="#3a2348" />
        </mesh>
      ))}
      <Bulbs at={bulbs} />
    </>
  );
}

function Bulbs({ at }: { at: Point[] }) {
  const mesh = useRef<InstancedMesh>(null);
  useLayoutEffect(() => {
    const place = new Object3D();
    at.forEach((point, index) => {
      place.position.set(...point);
      place.updateMatrix();
      mesh.current!.setMatrixAt(index, place.matrix);
    });
    mesh.current!.instanceMatrix.needsUpdate = true;
  }, [at]);
  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, at.length]} raycast={() => null} frustumCulled={false}>
      <sphereGeometry args={[0.08, 10, 8]} />
      <meshBasicMaterial color="#ffcb62" />
    </instancedMesh>
  );
}

/** A green pointer floating over each of your seats. */
function Markers({ hall, seats }: { hall: Hall; seats: MapSeat[] }) {
  const shape = useMemo(
    () =>
      mergeGeometries([
        new ConeGeometry(0.17, 0.34, 4).rotateX(Math.PI).translate(0, 1.42, 0.1),
        new CylinderGeometry(0.34, 0.34, 0.03, 24).translate(0, 0.03, 0),
      ]),
    [],
  );
  return seats.map((seat) => (
    <mesh key={seat.id} position={seatAt(hall, seat)} geometry={shape} raycast={() => null}>
      <meshBasicMaterial color="#7fdcae" />
    </mesh>
  ));
}

export interface CameraHandle {
  turn: (quarter: number) => void;
  zoom: (closer: boolean) => void;
}

const WIDE = 50;

/** Where the camera stands, what it looks at and how wide it sees, for the whole hall or from one seat. */
function shot(hall: Hall, sitting: MapSeat | null, aspect: number): { from: Vector3; to: Vector3; fov: number } {
  const { screen, width, depth, rows } = hall;
  if (sitting) {
    const from = new Vector3(...eyesAt(hall, sitting));
    const ahead = new Vector3(...screen.middle).sub(from);
    // A tall phone sees less to the sides, so it gets a wider view, up to a point.
    const across = (screen.width * 0.58) / ahead.length() / aspect;
    const fov = Math.min(80, Math.max(WIDE, (Math.atan(across) * 360) / Math.PI));
    // The controls turn around a point, so a point just in front of the eyes means looking around.
    return { from, to: from.clone().add(ahead.setLength(0.1)), fov };
  }
  // Step back until the screen and every row fit.
  const top = screen.middle[1] + screen.height / 2 + 0.6;
  const back = rowAt(rows - 1);
  const edges = [-width / 2, width / 2].flatMap((x) => [
    new Vector3(Math.sign(x) * (screen.width / 2 + 0.4), top, 0),
    new Vector3(x, back.y, back.z + 0.5),
  ]);
  const to = new Vector3(0, top * 0.36, depth * 0.45);
  const eye = new PerspectiveCamera(WIDE, aspect);
  let away = depth * 0.6;
  do {
    away *= 1.04;
    eye.position.set(0, 0.7, 1).setLength(away).add(to);
    eye.lookAt(to);
    eye.updateMatrixWorld();
  } while (away < 200 && edges.some((edge) => outside(edge.clone().project(eye))));
  return { from: eye.position, to, fov: WIDE };
}

const outside = ({ x, y, z }: Vector3) => Math.abs(x) > 0.96 || Math.abs(y) > 0.94 || z > 1;

function Camera({ hall, sitting, handle }: { hall: Hall; sitting: MapSeat | null; handle: RefObject<CameraHandle | null> }) {
  const canvas = useThree((state) => state.gl.domElement);
  const camera = useThree((state) => state.camera) as PerspectiveCamera;
  const invalidate = useThree((state) => state.invalidate);
  const aspect = useThree((state) => state.size.width / state.size.height);
  const controls = useRef<OrbitControls>(null);
  const flight = useRef<ReturnType<typeof shot> | null>(null);
  const arrived = useRef(false);
  const settle = useRef(() => {});
  // Moving the camera during a flight ends the flight first, so nobody is left floating half way.
  const land = useRef(() => {
    const goal = flight.current;
    if (!goal) return;
    flight.current = null;
    camera.position.copy(goal.from);
    camera.fov = goal.fov;
    camera.updateProjectionMatrix();
    controls.current!.target.copy(goal.to);
    controls.current!.update();
    settle.current();
  });

  useEffect(() => {
    const made = new OrbitControls(camera, canvas);
    made.enablePan = false;
    made.enableDamping = false;
    made.addEventListener("change", () => invalidate());
    made.addEventListener("start", () => land.current());
    // On a phone, sliding up or down still scrolls the page. Sliding sideways turns the hall.
    canvas.style.touchAction = "pan-y";
    // A plain mouse wheel scrolls the page too. Ctrl and the wheel, or a pinch, zooms.
    const wheel = (event: WheelEvent) => {
      if (!event.ctrlKey) event.stopImmediatePropagation();
    };
    const parent = canvas.parentElement!;
    parent.addEventListener("wheel", wheel, { capture: true });
    controls.current = made;
    return () => {
      parent.removeEventListener("wheel", wheel, { capture: true });
      made.dispose();
    };
  }, [camera, canvas, invalidate]);

  useEffect(() => {
    const made = controls.current!;
    const next = shot(hall, sitting, aspect);
    const away = next.from.distanceTo(next.to);
    made.enableZoom = !sitting;
    // Reset before the flight, because the limits would otherwise hold the camera back.
    made.minDistance = 0;
    made.maxDistance = Infinity;
    made.minPolarAngle = sitting ? Math.PI * 0.25 : 0.15;
    made.maxPolarAngle = sitting ? Math.PI * 0.75 : Math.PI * 0.46;
    // From a seat, dragging moves the picture with the finger, as in a street view.
    made.rotateSpeed = sitting ? -0.35 : 0.6;
    settle.current = () => {
      made.minDistance = sitting ? 0.1 : away * 0.35;
      made.maxDistance = sitting ? 0.1 : away * 1.4;
    };
    if (!arrived.current || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      camera.position.copy(next.from);
      made.target.copy(next.to);
      camera.fov = next.fov;
      camera.updateProjectionMatrix();
      made.update();
      settle.current();
      flight.current = null;
      arrived.current = true;
    } else {
      flight.current = next;
    }
    invalidate();
    return () => {
      flight.current = null;
    };
  }, [hall, sitting, camera, aspect, invalidate]);

  useFrame((_, seconds) => {
    const goal = flight.current;
    if (!goal) return;
    const made = controls.current!;
    const share = 1 - Math.exp(-6 * Math.min(seconds, 0.05));
    camera.position.lerp(goal.from, share);
    made.target.lerp(goal.to, share);
    camera.fov += (goal.fov - camera.fov) * share;
    if (camera.position.distanceTo(goal.from) < 0.02) {
      land.current();
      return;
    }
    camera.updateProjectionMatrix();
    camera.lookAt(made.target);
    invalidate();
  });

  useImperativeHandle(handle, () => ({
    turn(quarter) {
      land.current();
      controls.current!.rotateLeft((quarter * Math.PI) / 8);
      controls.current!.update();
    },
    zoom(closer) {
      land.current();
      if (closer) controls.current!.dollyIn(1.25);
      else controls.current!.dollyOut(1.25);
      controls.current!.update();
    },
  }));
  return null;
}

interface SceneProps {
  seats: SceneSeat[];
  columns: number;
  title: string;
  sitting: MapSeat | null;
  handle: RefObject<CameraHandle | null>;
  onPoint: (seat: MapSeat | null) => void;
  onPick: (seat: MapSeat) => void;
}

export function HallScene({ seats, columns, title, sitting, handle, onPoint, onPick }: SceneProps) {
  const all = seats.map(({ seat }) => seat);
  const size = `${Math.max(...all.map((seat) => seat.row))} ${columns}`;
  const hall = useMemo(() => hallOf(all, columns), [size]);
  const [open, folded] = useMemo(() => [openSeat(), foldedSeat()], []);
  const { free, taken, mine } = useMemo(() => {
    // Sitting down hides your own chair, or its back would fill the view.
    const shown = seats.filter(({ seat }) => seat.id !== sitting?.id);
    return {
      free: shown.filter((item) => item.free),
      taken: shown.filter((item) => !item.free),
      mine: shown.filter((item) => item.look === "selected").map(({ seat }) => seat),
    };
  }, [seats, sitting?.id]);
  return (
    <>
      <color attach="background" args={[NIGHT]} />
      <hemisphereLight args={["#ffffff", "#5a4a70", 2.2]} />
      <directionalLight position={[4, 14, 16]} intensity={1.4} />
      <pointLight position={[0, 3, 3]} intensity={30} color="#fff1d6" />
      <Room hall={hall} rows={hallRows(all, columns)} title={title} />
      {free.length > 0 && <Seats key={`free${free.length}`} hall={hall} shape={open} seats={free} onPoint={onPoint} onPick={onPick} />}
      {taken.length > 0 && <Seats key={`taken${taken.length}`} hall={hall} shape={folded} seats={taken} onPoint={onPoint} onPick={onPick} />}
      {!sitting && <Markers hall={hall} seats={mine} />}
      <Camera hall={hall} sitting={sitting} handle={handle} />
    </>
  );
}
