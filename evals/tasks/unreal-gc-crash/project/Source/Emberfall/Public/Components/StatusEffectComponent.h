#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Components/StatusEffectSpec.h"
#include "StatusEffectComponent.generated.h"

UCLASS(ClassGroup = (Ember), meta = (BlueprintSpawnableComponent))
class EMBERFALL_API UStatusEffectComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UStatusEffectComponent();

	void Apply(const FStatusEffectSpec& Spec);
	bool Has(FName EffectName) const;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	UPROPERTY(VisibleInstanceOnly, Category = "Effects")
	TArray<FStatusEffectSpec> Active;
};
