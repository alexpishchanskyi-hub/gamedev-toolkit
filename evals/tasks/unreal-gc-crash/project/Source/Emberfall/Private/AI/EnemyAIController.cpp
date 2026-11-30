#include "AI/EnemyAIController.h"
#include "BehaviorTree/BlackboardComponent.h"
#include "Characters/EnemyBase.h"
#include "Perception/AIPerceptionComponent.h"

AEnemyAIController::AEnemyAIController()
{
	Perception = CreateDefaultSubobject<UAIPerceptionComponent>(TEXT("Perception"));
}

void AEnemyAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	Perception->OnTargetPerceptionUpdated.AddDynamic(this, &AEnemyAIController::OnTargetPerceived);
	if (AEnemyBase* Enemy = Cast<AEnemyBase>(InPawn))
	{
		RunBehaviorTree(Enemy->GetBehaviorTree());
	}
}

void AEnemyAIController::OnTargetPerceived(AActor* Actor, FAIStimulus Stimulus)
{
	AEnemyBase* Enemy = Cast<AEnemyBase>(GetPawn());
	if (!Enemy || !Actor || !Actor->ActorHasTag(TEXT("Player")))
	{
		return;
	}
	AActor* NewTarget = Stimulus.WasSuccessfullySensed() ? Actor : nullptr;
	Enemy->SetCurrentTarget(NewTarget);
	GetBlackboardComponent()->SetValueAsObject(TargetKey, NewTarget);
}
