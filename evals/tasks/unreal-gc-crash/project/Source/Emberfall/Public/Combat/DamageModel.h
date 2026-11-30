#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "DamageModel.generated.h"

UCLASS(Blueprintable)
class EMBERFALL_API UDamageModel : public UObject
{
	GENERATED_BODY()

public:
	// Final damage after crits, armor and the target's status effects.
	virtual float Compute(float BaseDamage, const AActor* Target, bool& bOutCritical) const;

protected:
	UPROPERTY(EditDefaultsOnly, Category = "Damage")
	float CritChance = 0.1f;

	UPROPERTY(EditDefaultsOnly, Category = "Damage")
	float CritMultiplier = 2.f;

	UPROPERTY(EditDefaultsOnly, Category = "Damage")
	float BurningBonus = 0.25f;
};
