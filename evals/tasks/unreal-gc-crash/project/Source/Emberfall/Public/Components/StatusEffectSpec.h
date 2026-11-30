#pragma once

#include "CoreMinimal.h"
#include "StatusEffectSpec.generated.h"

USTRUCT(BlueprintType)
struct FStatusEffectSpec
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Effect")
	FName Name;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Effect")
	float Duration = 3.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Effect")
	float DamagePerSecond = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Effect")
	float SpeedMultiplier = 1.f;

	UPROPERTY(Transient)
	float TimeLeft = 0.f;
};
