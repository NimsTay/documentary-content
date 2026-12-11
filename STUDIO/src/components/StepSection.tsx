// One numbered module on the page. A locked module shows why it is locked instead of its contents
import type { ReactNode } from "react";

type StepSectionProps = {
  stepNumber: number;
  title: string;
  isDone: boolean;
  isLocked: boolean;
  lockedReason?: string;
  children: ReactNode;
};

export default function StepSection({ stepNumber, title, isDone, isLocked, lockedReason, children }: StepSectionProps) {
  return (
    <section className={"step-section" + (isLocked ? " locked" : "") + (isDone ? " done" : "")}>
      <h2>
        {stepNumber}. {title} {isDone ? "✅" : ""}
      </h2>
      {isLocked ? <p className="locked-reason">🔒 {lockedReason}</p> : children}
    </section>
  );
}
