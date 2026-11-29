#pragma once

#include "CoreMinimal.h"
#include "EnemyBase.generated.h"
#include "GameFramework/Character.h"

UCLASS()
class MYGAME_API AEnemyBase : public ACharacter
{
	GENERATED_BODY()

public:
	AEnemyBase();
	virtual void Tick(float DeltaSeconds) override;

	void SetTarget(AActor* NewTarget);

private:
	AActor* Target;

	float AttackRange = 200.f;
};
