// One numbered module on the page. A locked module shows why it is locked instead of its contents
import type { ReactNode } from "react";
import type { Step } from "../types";

type StepSectionProps = {
  step: Step;
  children: ReactNode;
};

export default function StepSection({ step, children }: StepSectionProps) {
  // Short status shown at the right of the title
  let statusText = "To do";
  if (step.isDone) {
    statusText = "Done";
  }
  if (step.isLocked) {
    statusText = "Locked";
  }
  if (step.hasFailed) {
    statusText = "Failed";
  }

  return (
    <section id={"step-" + step.stepNumber} className={"step-section" + (step.isLocked ? " locked" : "") + (step.isDone ? " done" : "") + (step.hasFailed ? " failed" : "")}>
      <div className="step-number">{step.stepNumber}</div>
      <div className="step-body">
        <div className="step-heading">
          <h3>{step.title}</h3>
          <span className="tool-name">{step.toolName}</span>
          <span className="step-status">{statusText}</span>
        </div>
        {step.isLocked ? <p className="locked-reason">{step.lockedReason}</p> : children}
      </div>
    </section>
  );
}
