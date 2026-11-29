#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "HealthComponent.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnHealthChanged, float, Current, float, Max);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnDied, AActor*, Killer);

UCLASS(ClassGroup = (Ember), meta = (BlueprintSpawnableComponent))
class EMBERFALL_API UHealthComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UHealthComponent();

	void ApplyDamage(float Amount, AActor* Instigator);
	void Heal(float Amount);
	bool IsDead() const { return Current <= 0.f; }
	float GetFraction() const { return Max > 0.f ? Current / Max : 0.f; }

	UPROPERTY(BlueprintAssignable, Category = "Health")
	FOnHealthChanged OnHealthChanged;

	UPROPERTY(BlueprintAssignable, Category = "Health")
	FOnDied OnDied;

protected:
	virtual void BeginPlay() override;

	UPROPERTY(EditDefaultsOnly, Category = "Health")
	float Max = 100.f;

	UPROPERTY(VisibleInstanceOnly, Category = "Health")
	float Current = 0.f;
};
