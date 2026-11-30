#include "AI/BTTask_Attack.h"
#include "AIController.h"
#include "Characters/EnemyBase.h"
#include "Combat/WeaponBase.h"

UBTTask_Attack::UBTTask_Attack()
{
	NodeName = TEXT("Attack Target");
}

EBTNodeResult::Type UBTTask_Attack::ExecuteTask(UBehaviorTreeComponent& OwnerComp, uint8* NodeMemory)
{
	AEnemyBase* Enemy = Cast<AEnemyBase>(OwnerComp.GetAIOwner()->GetPawn());
	AActor* Target = Enemy ? Enemy->GetCurrentTarget() : nullptr;
	if (!Target || Enemy->GetDistanceTo(Target) > MaxRange)
	{
		return EBTNodeResult::Failed;
	}
	TArray<AActor*> Attached;
	Enemy->GetAttachedActors(Attached);
	for (AActor* Child : Attached)
	{
		if (AWeaponBase* Weapon = Cast<AWeaponBase>(Child))
		{
			Weapon->Fire();
			return EBTNodeResult::Succeeded;
		}
	}
	return EBTNodeResult::Failed;
}
