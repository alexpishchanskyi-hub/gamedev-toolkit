#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "EnemyBase.generated.h"

class UHealthComponent;
class UBehaviorTree;
class AWeaponBase;
class UItemData;
class UMaterialInstanceDynamic;

UCLASS()
class EMBERFALL_API AEnemyBase : public ACharacter
{
	GENERATED_BODY()

public:
	AEnemyBase();

	UBehaviorTree* GetBehaviorTree() const { return BehaviorTree; }
	AActor* GetCurrentTarget() const { return CurrentTarget.Get(); }
	void SetCurrentTarget(AActor* NewTarget) { CurrentTarget = NewTarget; }

protected:
	virtual void BeginPlay() override;

	UFUNCTION()
	void HandleDeath(AActor* Killer);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Stats")
	TObjectPtr<UHealthComponent> Health;

	UPROPERTY(EditDefaultsOnly, Category = "AI")
	TObjectPtr<UBehaviorTree> BehaviorTree;

	UPROPERTY(EditDefaultsOnly, Category = "Combat")
	TSubclassOf<AWeaponBase> WeaponClass;

	UPROPERTY(Transient)
	TObjectPtr<AWeaponBase> Weapon;

	UPROPERTY(EditDefaultsOnly, Category = "Loot")
	TArray<TObjectPtr<UItemData>> LootTable;

	UPROPERTY(Transient)
	UMaterialInstanceDynamic* HitFlashMaterial = nullptr;

private:
	// the player can die or leave; a weak pointer reads as null then
	TWeakObjectPtr<AActor> CurrentTarget;
};
