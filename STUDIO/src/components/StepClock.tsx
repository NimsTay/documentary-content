// A 1950s style ball clock where every ball is one pipeline step: a ball turns green once its step is done and red if it failed
import type { Step } from "../types";

type StepClockProps = {
  steps: Step[];
};

export default function StepClock({ steps }: StepClockProps) {
  const doneCount = steps.filter((step) => step.isDone).length;

  return (
    <svg className="step-clock" viewBox="0 0 200 200" role="img" aria-label={doneCount + " of " + steps.length + " steps done"}>
      {steps.map((step, stepIndex) => {
        // Step 1 sits just right of the top, the last step sits at the top
        const angle = ((stepIndex + 1) / steps.length) * 2 * Math.PI - Math.PI / 2;
        const ballX = 100 + Math.cos(angle) * 82;
        const ballY = 100 + Math.sin(angle) * 82;
        return (
          <g key={step.stepNumber}>
            <line x1="100" y1="100" x2={ballX} y2={ballY} />
            <circle cx={ballX} cy={ballY} r="10" className={"ball" + (step.isDone ? " done" : "") + (step.hasFailed ? " failed" : "")} />
          </g>
        );
      })}
      <circle cx="100" cy="100" r="34" className="clock-face" />
      <text x="100" y="108" textAnchor="middle">{doneCount}/{steps.length}</text>
    </svg>
  );
}
