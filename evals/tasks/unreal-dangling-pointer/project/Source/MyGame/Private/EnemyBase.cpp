#include "EnemyBase.h"

AEnemyBase::AEnemyBase()
{
	PrimaryActorTick.bCanEverTick = true;
}

void AEnemyBase::SetTarget(AActor* NewTarget)
{
	Target = NewTarget;
}

void AEnemyBase::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Target && FVector::Dist(GetActorLocation(), Target->GetActorLocation()) < AttackRange)
	{
		// attack
	}
}
